"""Draws the world model's belief as a picture. It only uses what get_map() returns.

    python3 round1/track3_spatial/draw_map.py

Writes outputs/map_first_10.png and outputs/map_final.png.
"""
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "starter"))
from world_model import OFFSET, ROOM_SIZE_M, WorldModel  # noqa: E402

SCALE = 75  # pixels per metre
DRAWN_ROOM_M = 3.1  # smaller than a real room, so the doorways fit in the gaps
HALF_ROOM = DRAWN_ROOM_M / 2 * SCALE
GAP = (ROOM_SIZE_M - DRAWN_ROOM_M) * SCALE
MARGIN = HALF_ROOM + GAP + 15  # from the outermost room centre to the edge of the map
TITLE_HEIGHT = 50
LEGEND_WIDTH = 290
LINE_HEIGHT = 19

DOOR_COLOURS = {"open": (34, 150, 70), "blocked": (210, 40, 40), "unknown": (150, 150, 150)}
BLACK, DARK_GREY, ORANGE = (30, 30, 30), (110, 110, 110), (200, 95, 0)
WHITE, ROOM_FILL = (255, 255, 255), (246, 248, 252)
FONT = ImageFont.load_default(14)
BIG_FONT = ImageFont.load_default(20)


# ---------------------------------------------------------- what to draw
def replay(observations):
    """Feed the observations to a new world model and return its map."""
    wm = WorldModel()
    for observation in observations:
        wm.update_world_model(observation)
    return wm.get_map()


def unvisited_glimpses(world):
    """Glimpsed rooms we have not visited. The visited ones are already drawn as rooms."""
    return [g for g in world["glimpsed_rooms"].values() if g["visited_as"] is None]


def display_name(record):
    """The object's ID, plus how sure we are if its identity is only inferred."""
    identity = record["identity"]
    if identity["status"] != "inferred":
        return record["id"]
    return f"{record['id']} (inferred {round(identity['confidence'], 2)})"


def room_lines(world, room):
    """(text, colour) for each line in a room: objects here, then missing and moved ones."""
    here, changed = [], []
    for record in world["objects"].values():
        if record["location"] == room and record["status"] == "contradicted":
            changed += [(f"? {display_name(record)}", ORANGE),
                        (f"   missing since step {missed_since(record)}", ORANGE)]
        elif record["location"] == room:
            here.append((display_name(record), BLACK))
        elif last_step_in(record, room) is not None:
            changed += [(f"X {record['id']} was here,", ORANGE),
                        (f"   last seen step {last_step_in(record, room)},", ORANGE),
                        (f"   now in {record['location']}", ORANGE)]
    return here + changed


def last_step_in(record, room):
    """The last step this object was seen in this room, or None."""
    steps = [e["step"] for e in record["history"]
             if e["event"] in ("seen", "moved") and e["room"] == room]
    return steps[-1] if steps else None


def missed_since(record):
    """The first step a missing object was missed, after its last sighting."""
    return next(e["step"] for e in record["history"]
                if e["event"] == "missed" and e["step"] > record["last_seen_step"])


# ---------------------------------------------------------- metres to pixels
def map_corners(world):
    """Smallest x, largest x, smallest y and largest y of the places we will draw."""
    places = list(world["rooms"].values()) + unvisited_glimpses(world)
    xs = [place["xy"][0] for place in places]
    ys = [place["xy"][1] for place in places]
    return min(xs), max(xs), min(ys), max(ys)


def to_pixels(xy, corners):
    """East is right. North is up, so y is flipped, because pixel rows count downwards."""
    min_x, _, _, max_y = corners
    return MARGIN + (xy[0] - min_x) * SCALE, TITLE_HEIGHT + MARGIN + (max_y - xy[1]) * SCALE


def picture_size(corners):
    min_x, max_x, min_y, max_y = corners
    width = 2 * MARGIN + (max_x - min_x) * SCALE + LEGEND_WIDTH
    height = TITLE_HEIGHT + 2 * MARGIN + (max_y - min_y) * SCALE
    return round(width), round(max(height, 420))  # 420 leaves room for the legend


# ---------------------------------------------------------- drawing
def draw_dashed_line(draw, start, end, colour, dash=9):
    """Pillow has no dashed lines, so draw short pieces with gaps between them."""
    (x1, y1), (x2, y2) = start, end
    length = abs(x2 - x1) + abs(y2 - y1)  # every line we dash is straight across or down
    for i in range(0, int(length), 2 * dash):
        a, b = i / length, min(i + dash, length) / length
        draw.line([x1 + (x2 - x1) * a, y1 + (y2 - y1) * a,
                   x1 + (x2 - x1) * b, y1 + (y2 - y1) * b], fill=colour, width=3)


def draw_dashed_box(draw, left, top, right, bottom, colour):
    corners = [(left, top), (right, top), (right, bottom), (left, bottom)]
    for start, end in zip(corners, corners[1:] + corners[:1]):
        draw_dashed_line(draw, start, end, colour)


def draw_lines(draw, x, y, lines):
    for text, colour in lines:
        draw.text((x, y), text, fill=colour, font=FONT)
        y += LINE_HEIGHT


def draw_room(draw, world, room, corners):
    x, y = to_pixels(world["rooms"][room]["xy"], corners)
    draw.rectangle([x - HALF_ROOM, y - HALF_ROOM, x + HALF_ROOM, y + HALF_ROOM],
                   fill=ROOM_FILL, outline=BLACK, width=3)
    draw.text((x - HALF_ROOM + 12, y - HALF_ROOM + 9), room, fill=BLACK, font=BIG_FONT)
    draw_lines(draw, x - HALF_ROOM + 12, y - HALF_ROOM + 38, room_lines(world, room))


def draw_glimpse(draw, glimpse, corners):
    x, y = to_pixels(glimpse["xy"], corners)
    draw_dashed_box(draw, x - HALF_ROOM, y - HALF_ROOM, x + HALF_ROOM, y + HALF_ROOM, DARK_GREY)
    lines = [("Not visited", DARK_GREY), ("Seen through a doorway:", DARK_GREY)]
    lines += [(f"   {label}", DARK_GREY) for label in glimpse["labels"] or ["no large objects"]]
    draw_lines(draw, x - HALF_ROOM + 12, y - HALF_ROOM + 12, lines)


def door_position(world, room, direction, corners):
    """The middle of one wall of a room, in pixels."""
    x, y = to_pixels(world["rooms"][room]["xy"], corners)
    dx, dy = OFFSET[direction]
    return x + dx * HALF_ROOM, y - dy * HALF_ROOM


def draw_doorway(draw, world, doorway, corners):
    """A line between two rooms, or a stub if we do not know the far side."""
    ends = [door_position(world, room, direction, corners)
            for room, direction in doorway["sides"].items()]
    if len(ends) == 1:
        dx, dy = OFFSET[next(iter(doorway["sides"].values()))]
        ends.append((ends[0][0] + dx * GAP, ends[0][1] - dy * GAP))
    draw.line(ends, fill=DOOR_COLOURS[doorway["status"]], width=12)


def draw_legend(draw, x, y):
    draw.text((x, y), "Legend", fill=BLACK, font=BIG_FONT)
    y += 38
    draw.rectangle([x, y, x + 36, y + 22], fill=ROOM_FILL, outline=BLACK, width=3)
    draw.text((x + 50, y + 2), "Visited room", fill=BLACK, font=FONT)
    y += 36
    draw_dashed_box(draw, x, y, x + 36, y + 22, DARK_GREY)
    draw.text((x + 50, y + 2), "Glimpsed, not visited", fill=BLACK, font=FONT)
    for status, meaning in (("open", "Open: walked through"), ("blocked", "Blocked: found locked"),
                            ("unknown", "Unknown: never tried")):
        y += 36
        draw.line([x, y + 11, x + 36, y + 11], fill=DOOR_COLOURS[status], width=12)
        draw.text((x + 50, y + 2), meaning, fill=BLACK, font=FONT)
    for symbol, meaning in (("X", "Object moved away"), ("?", "Object missing")):
        y += 36
        draw.text((x + 13, y - 2), symbol, fill=ORANGE, font=BIG_FONT)
        draw.text((x + 50, y + 2), meaning, fill=BLACK, font=FONT)
    draw.text((x, y + 36), "North is up", fill=DARK_GREY, font=FONT)


def draw_map(world, step):
    """Draw one map from get_map() and return the picture."""
    corners = map_corners(world)
    image = Image.new("RGB", picture_size(corners), WHITE)
    draw = ImageDraw.Draw(image)
    draw.text((20, 14), f"World model after step {step}", fill=BLACK, font=BIG_FONT)
    for glimpse in unvisited_glimpses(world):
        draw_glimpse(draw, glimpse, corners)
    for room in world["rooms"]:
        draw_room(draw, world, room, corners)
    for doorway in world["doorways"].values():
        draw_doorway(draw, world, doorway, corners)
    draw_legend(draw, image.width - LEGEND_WIDTH + 25, TITLE_HEIGHT + 10)
    return image


def main():
    lines = (HERE / "observations.jsonl").read_text().splitlines()
    observations = [json.loads(line) for line in lines]
    (HERE / "outputs").mkdir(exist_ok=True)
    for name, seen in (("map_first_10", observations[:10]), ("map_final", observations)):
        path = HERE / "outputs" / f"{name}.png"
        draw_map(replay(seen), seen[-1]["t"]).save(path)
        print(f"Saved {path}")


if __name__ == "__main__":
    main()
