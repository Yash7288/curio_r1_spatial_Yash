# Evaluation plan

Status: waiting for approval. No evaluation code or scenarios have been written, and no scenario
has been run.

`world_model.py` will not be changed. If a scenario fails, the failure is reported.

## Order of work

1. Write the scenarios with their correct answers, and `evaluate.py`. Check only that the files
   load. Do not run the model on them. **Stop.**
2. You check the answers and commit them. The commit shows they were set before the run.
3. Run the evaluation and the ablation, write the cause of each failure, and report. **Stop.**

After step 2 the answers are frozen. If one turns out to be wrong, I tell you and we record the
correction instead of changing it quietly.

## Files

| file | contents |
|---|---|
| `tests/scenarios/*.json` | One file per scenario, with observations and correct answers |
| `tests/scenarios/supplied.json` | Correct answers for the kit's 23 observations |
| `tests/evaluate.py` | Runs everything, prints the report |
| `tests/failure_causes.json` | One cause per failure, written after the run |
| `tests/evaluation_results.json` | All numbers and failures from the last run |
| `tests/test_evaluate.py` | Checks that the scoring itself counts correctly |

A scenario file has:

- `checks`: what it tests, and `harder_than_kit`: why.
- `observations`: the same format as `observations.jsonl`.
- `true_objects`: which real object each detection is, by step and `det_id`.
- `doors`: the correct status of a doorway at chosen steps.
- `queries`: function, arguments, the step to ask after, and the expected fields.

## Scenarios

| # | scenario | what it checks | correct answer, set by hand |
|---|---|---|---|
| 1 | Noisy positions | Poses off by more than 1 m, and small errors in bearing and distance | Same objects throughout, and both sides of an unwalked doorway are one doorway |
| 2 | Missing detections | The camera skips an object for some frames, then sees it in the same place | One object, one ID |
| 3 | Skipped, with a lookalike | A blue vase in A is skipped while a different blue vase is seen in B | Two objects |
| 4 | Two red cups, one moves | One cup stays and the other appears in another room | The moved cup keeps its ID, and so does the one that stayed |
| 5 | Two red cups, both vanish | One red cup then appears elsewhere | The evidence cannot say which, so the model must not pick one |
| 6 | Door changes three times | Open, blocked, open, blocked | The right status after each change, and routes that follow it |
| 7 | Move within one room | An object shifts 1.5 m in the same room | One object, one ID |
| 8 | Seen before missed | An object is seen in its new room before its old room is revisited | One object, one ID |
| 9 | Cup replaced by another colour | A blue cup stands where a red one was, and the red one is in another room | Two objects, both followed correctly |
| 10 | Only ever half hidden | A hidden cup vanishes, and a cup with no reported colour appears elsewhere | Two objects |
| 11 | Unexplored and locked | Glimpsed, locked and untried doorways together | The right places, reasons and unknown answers |

Scenarios 7 and 8 are known limits, and 10 is the gap I reported in Part 3. I expect them to fail.
They are included because the correct answer is what really happened, not what the model can do.
Scenario 3 may fail too.

## Measures

**Object-matching error rate** = wrong detections / all scored detections.

Each detection is one decision. It is correct if:

- the object was seen before, and it gets the same ID as at its previous sighting, or
- the object is new, and it gets an ID never used before.

So one mistake is not counted again at every later sighting. I will split errors into two kinds:
**split** (a known object got a new ID) and **mix-up** (it got another object's ID). First sightings
are usually easy, so I will also report the rate for repeat sightings alone.

In scenario 5 the evidence cannot decide, so that detection is not scored. A query checks that the
model did not guess. The number of unscored detections is reported.

**Door status accuracy** = correct checks / all checks. I check each doorway at every step where its
status should change, and at the end. It is looked up from each side we have seen, so a doorway
wrongly stored as two records shows up. The answer is what the evidence supports, so an untried
door is `unknown`. Checking every step would raise the score with repeated easy answers.

**Query accuracy** = correct queries / all queries. A query is correct only if every expected field
matches. Every query function is used at least once in each group.

All three are reported as a rate with its counts, such as `4.0% (2/50)`, separately for the supplied
data and my scenarios. They are never averaged together.

## Ablation: colour matching off

`evaluate.py` defines `ColourBlindModel`, a subclass of `WorldModel`. It overrides only
`_could_match` and `_could_have_moved`, hiding the colour from both rules. Colours are still stored,
so `last_seen("cup", color="red")` still works. Everything else is the same code.

Every scenario and the supplied data are rerun, giving a before and after table for all three
measures, plus a list of which decisions changed.

In the supplied data the only cup sightings are red, and no label appears in two colours. So I
expect no change there, and scenario 9 to get worse.

## Failure list

Every failure, from both runs, is listed with:

- **Input:** scenario, step, and the detection, door or query
- **Output:** what the model said
- **Expected:** the answer set by hand
- **Cause:** the rule in `world_model.py` responsible, in one or two sentences

Causes are written after reading the code path for that failure. A failure with no cause yet is
printed as `CAUSE NOT WRITTEN`, so none can be missed.

## Checking the scoring

`tests/test_evaluate.py` gives the scoring functions small made-up results with known mistakes:

1. A split counts as one error, not one per later sighting.
2. A mix-up is counted as a mix-up.
3. A wrong or missing doorway counts as wrong.
4. A query with one wrong field counts as wrong.
5. `ColourBlindModel` ignores colour and still stores it.

The 58 existing tests must still pass.

## Limits of this evaluation

- **The supplied answers are not blind.** I have already seen the model's output on that data. The
  answers can be worked out from the observations alone, but you should check them yourself.
- **One supplied answer is a judgement.** I label the red cup in R3 as the same cup as in R4. The
  data fits this, but only the hidden map could prove it, and I will not read it.
- **I know the code.** I wrote both the model and these scenarios, so they show where it breaks, not
  how often it would fail in a new house.
- **The numbers are small.** One decision can move a rate by several points, so counts are shown.
