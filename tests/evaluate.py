"""Scores the world model against answers set by hand, then again with colour matching off.

    python3 tests/evaluate.py --check    # only check that the files are complete, run nothing
    python3 tests/evaluate.py            # run everything and write evaluation_results.json

The supplied data and my own scenarios are always reported separately.
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TRACK = HERE.parent / "round1/track3_spatial"
sys.path.insert(0, str(TRACK / "starter"))
from world_model import WorldModel, room_offset, step_of  # noqa: E402

QUERIES = ("get_spatial_context", "relation_between", "connection_between", "reachable_rooms",
           "shortest_known_route", "unverified_connections", "last_seen", "promising_unexplored")
MEASURES = ("matching", "matching_repeats", "doors", "queries")
IN_ORDER = ("route", "history")  # lists whose order matters


# ---------------------------------------------------------- ablation
def hide_colour(attributes):
    return {name: value for name, value in attributes.items() if name != "color"}


class ColourBlindModel(WorldModel):
    """The same model, but the two matching rules cannot see colour. Colour is still stored."""

    def _could_match(self, record, room, detection, offset):
        return super()._could_match(*self._without_colour(record, detection, room), offset)

    def _could_have_moved(self, record, room, detection):
        return super()._could_have_moved(*self._without_colour(record, detection, room))

    def _without_colour(self, record, detection, room):
        state = {**record["state"], "attributes": hide_colour(record["state"]["attributes"])}
        blind_detection = {**detection, "attributes": hide_colour(detection["attributes"])}
        return {**record, "state": state}, room, blind_detection


# ---------------------------------------------------------- loading
def load_scenarios():
    """Every scenario file. The supplied one takes its observations from the kit."""
    scenarios = []
    for path in sorted((HERE / "scenarios").glob("*.json")):
        scenario = json.loads(path.read_text())
        scenario["name"] = path.stem
        if path.stem == "supplied":
            lines = (TRACK / "observations.jsonl").read_text().splitlines()
            scenario["observations"] = [json.loads(line) for line in lines]
        scenarios.append(scenario)
    return scenarios


def problems_in(scenario):
    """Mistakes in a scenario file, found without running the model."""
    problems = []
    steps = [step_of(o) for o in scenario["observations"]]
    if steps != sorted(set(steps)):
        problems.append("steps are not in order")
    for o in scenario["observations"]:
        labelled = scenario["true_objects"].get(str(step_of(o)), {})
        if set(labelled) != {d["det_id"] for d in o["detections"]}:
            problems.append(f"step {step_of(o)}: detections and true objects differ")
    for check in scenario["doors"]:
        if check["step"] not in steps:
            problems.append(f"door check at missing step {check['step']}")
    for query in scenario["queries"]:
        if query["after_step"] not in steps or query["function"] not in QUERIES:
            problems.append(f"bad query {query}")
    return problems


# ---------------------------------------------------------- running one scenario
def run(scenario, model_class):
    """Replay a scenario. Returns what the model decided, for scoring."""
    wm = model_class()
    decisions, doors, queries = [], [], []
    for observation in scenario["observations"]:
        step = step_of(observation)
        wm.update_world_model(observation)
        world = wm.get_map()
        for detection in observation["detections"]:
            true_object = scenario["true_objects"][str(step)][detection["det_id"]]
            decisions.append({"step": step, "det_id": detection["det_id"], "true": true_object,
                              "assigned": assigned_id(world, observation, detection)})
        doors += [{**check, "actual": door_status(world, check["room"], check["direction"])}
                  for check in scenario["doors"] if check["step"] == step]
        queries += [{**query, "actual": ask(wm, query)}
                    for query in scenario["queries"] if query["after_step"] == step]
    return {"decisions": decisions, "doors": doors, "queries": queries}


def assigned_id(world, observation, detection):
    """Which object the model decided this detection was, read from the object histories."""
    offset = room_offset(observation["pose"], detection)
    for record in world["objects"].values():
        for entry in record["history"]:
            if (record["label"] == detection["label"] and entry["step"] == step_of(observation)
                    and entry["event"] in ("seen", "moved") and entry["offset"] == offset):
                return record["id"]
    return None


def door_status(world, room, direction):
    for doorway in world["doorways"].values():
        if doorway["sides"].get(room) == direction:
            return doorway["status"]
    return "no doorway recorded"


def ask(wm, query):
    """Call one query function. A crash counts as a wrong answer, not as a stopped run."""
    try:
        answer = getattr(wm, query["function"])(*query["args"], **query.get("kwargs", {}))
        return json.loads(json.dumps(answer))
    except Exception as error:
        return f"crashed: {error!r}"


# ---------------------------------------------------------- scoring
def score_matching(decisions):
    """Compare each detection with the previous sighting of the same real object."""
    last_id, used, results = {}, set(), []
    for decision in decisions:
        true, assigned = decision["true"], decision["assigned"]
        repeat = true in last_id
        if true is None:
            kind = "not scored"
        elif repeat and assigned == last_id[true]:
            kind = "correct"
        elif not repeat and assigned is not None and assigned not in used:
            kind = "correct"
        else:
            kind = "mix-up" if assigned in used else "split"
        expected = last_id[true] if repeat else "a new ID"
        results.append({**decision, "kind": kind, "repeat": repeat, "expected": expected})
        if true is not None:
            last_id[true] = assigned
        used.add(assigned)
    return results


def matches(expected, actual, ordered=False):
    """True if every expected field is right. Extra fields in the answer are ignored."""
    if isinstance(expected, dict) and "contains" in expected:
        return isinstance(actual, str) and all(text in actual for text in expected["contains"])
    if isinstance(expected, dict):
        return isinstance(actual, dict) and all(
            key in actual and matches(value, actual[key], key in IN_ORDER)
            for key, value in expected.items())
    if isinstance(expected, list):
        if not isinstance(actual, list) or len(expected) != len(actual):
            return False
        if ordered:
            return all(matches(e, a) for e, a in zip(expected, actual))
        return matches_in_any_order(expected, actual)
    return expected == actual


def matches_in_any_order(expected, actual):
    """Pair each expected item with a different answer item."""
    left = list(actual)
    for item in expected:
        found = [i for i, candidate in enumerate(left) if matches(item, candidate)]
        if not found:
            return False
        left.pop(found[0])
    return True


def score(result):
    """Turn one scenario's result into counts and a list of failures."""
    matched = score_matching(result["decisions"])
    scored = [m for m in matched if m["kind"] != "not scored"]
    repeats = [m for m in scored if m["repeat"]]
    wrong = [m for m in scored if m["kind"] != "correct"]
    wrong_doors = [d for d in result["doors"] if d["actual"] != d["status"]]
    wrong_queries = [q for q in result["queries"] if not matches(q["expected"], q["actual"])]
    counts = {"matching": [len(wrong), len(scored)],
              "matching_repeats": [sum(m["repeat"] for m in wrong), len(repeats)],
              "doors": [len(result["doors"]) - len(wrong_doors), len(result["doors"])],
              "queries": [len(result["queries"]) - len(wrong_queries), len(result["queries"])]}
    extra = {"not_scored": len(matched) - len(scored),
             "splits": sum(m["kind"] == "split" for m in wrong),
             "mix_ups": sum(m["kind"] == "mix-up" for m in wrong)}
    return {"counts": counts, "extra": extra,
            "failures": describe_failures(wrong, wrong_doors, wrong_queries)}


def describe_failures(matching, doors, queries):
    failures = [{"input": f"step {m['step']}, detection {m['det_id']}, really {m['true']}",
                 "output": f"{m['assigned']} ({m['kind']})", "expected": m["expected"]}
                for m in matching]
    failures += [{"input": f"step {d['step']}, {d['direction']} doorway of {d['room']}",
                  "output": d["actual"], "expected": d["status"]} for d in doors]
    for q in queries:
        arguments = [repr(a) for a in q["args"]]
        arguments += [f"{name}={value!r}" for name, value in q.get("kwargs", {}).items()]
        failures.append({"input": f"after step {q['after_step']}, "
                                  f"{q['function']}({', '.join(arguments)})",
                         "output": q["actual"], "expected": q["expected"]})
    return failures


# ---------------------------------------------------------- reporting
def evaluate(scenarios, model_class, run_name, causes):
    """Score every scenario and add up the two groups separately."""
    groups = {group: {"counts": {m: [0, 0] for m in MEASURES},
                      "extra": {"not_scored": 0, "splits": 0, "mix_ups": 0}}
              for group in ("supplied", "mine")}
    per_scenario, failures = {}, []
    for scenario in scenarios:
        result = score(run(scenario, model_class))
        per_scenario[scenario["name"]] = result["counts"]
        group = groups["supplied" if scenario["name"] == "supplied" else "mine"]
        for measure, (part, total) in result["counts"].items():
            group["counts"][measure][0] += part
            group["counts"][measure][1] += total
        for name, count in result["extra"].items():
            group["extra"][name] += count
        for failure in result["failures"]:
            key = f"{run_name} | {scenario['name']} | {failure['input']}"
            failures.append({"key": key, **failure,
                             "cause": causes.get(key, "CAUSE NOT WRITTEN")})
    return {"groups": groups, "per_scenario": per_scenario, "failures": failures}


def rate(count):
    part, total = count
    return f"{100 * part / total:.1f}% ({part}/{total})" if total else "none (0/0)"


def print_report(before, after):
    titles = {"matching": "Matching error rate", "matching_repeats": "  repeat sightings only",
              "doors": "Door status accuracy", "queries": "Query accuracy"}
    for group, title in (("supplied", "SUPPLIED DATA"), ("mine", "MY SCENARIOS")):
        print(f"\n{title}\n{'':26}{'colour on':>18}{'colour off':>18}")
        for measure in MEASURES:
            values = [rate(r["groups"][group]["counts"][measure]) for r in (before, after)]
            print(f"{titles[measure]:26}{values[0]:>18}{values[1]:>18}")
        for name in ("splits", "mix_ups", "not_scored"):
            values = [r["groups"][group]["extra"][name] for r in (before, after)]
            print(f"{'  ' + name.replace('_', ' '):26}{values[0]:>18}{values[1]:>18}")
    print("\nPER SCENARIO (colour on -> colour off)")
    for name, counts in before["per_scenario"].items():
        other = after["per_scenario"][name]
        cells = [f"{m} {counts[m][0]}/{counts[m][1]} -> {other[m][0]}/{other[m][1]}"
                 for m in ("matching", "doors", "queries")]
        print(f"  {name}: " + ", ".join(cells))
    for title, result in (("COLOUR ON", before), ("COLOUR OFF", after)):
        print(f"\nFAILURES, {title}: {len(result['failures'])}")
        for failure in result["failures"]:
            print(f"- {failure['key']}")
            for field in ("output", "expected", "cause"):
                print(f"    {field}: {failure[field]}")


def check(scenarios):
    """Report file problems and counts. This never creates a world model."""
    ok = True
    for scenario in scenarios:
        problems = problems_in(scenario)
        ok = ok and not problems
        detections = sum(len(o["detections"]) for o in scenario["observations"])
        print(f"{scenario['name']}: {detections} detections, {len(scenario['doors'])} door checks, "
              f"{len(scenario['queries'])} queries, problems: {problems or 'none'}")
    for title, own in (("supplied", False), ("mine", True)):
        used = {q["function"] for s in scenarios if (s["name"] != "supplied") == own
                for q in s["queries"]}
        print(f"query functions not used ({title}): {sorted(set(QUERIES) - used) or 'none'}")
    return ok


def main():
    scenarios = load_scenarios()
    if "--check" in sys.argv:
        sys.exit(0 if check(scenarios) else 1)
    causes_path = HERE / "failure_causes.json"
    causes = json.loads(causes_path.read_text()) if causes_path.exists() else {}
    before = evaluate(scenarios, WorldModel, "colour on", causes)
    after = evaluate(scenarios, ColourBlindModel, "colour off", causes)
    results = {"colour_on": before, "colour_off": after}
    (HERE / "evaluation_results.json").write_text(json.dumps(results, indent=2) + "\n")
    print_report(before, after)


if __name__ == "__main__":
    main()
