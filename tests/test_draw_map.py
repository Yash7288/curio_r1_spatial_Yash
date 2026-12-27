"""Map pictures. The rooms are the invented square from test_queries.py."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "round1/track3_spatial"))
from draw_map import (DOOR_COLOURS, door_position, draw_map, map_corners, replay,  # noqa: E402
                      room_lines, to_pixels, unvisited_glimpses)
from test_queries import CUP, TABLE, see  # noqa: E402


def colour_between(world, image, side_a, side_b):
    """The pixel halfway between two walls, each given as (room, direction)."""
    corners = map_corners(world)
    (x1, y1), (x2, y2) = [door_position(world, *side, corners) for side in (side_a, side_b)]
    return image.getpixel((round((x1 + x2) / 2), round((y1 + y2) / 2)))


def test_north_is_up_and_east_is_right():
    corners = (0, 4, 0, 4)
    x, y = to_pixels((0, 0), corners)
    assert to_pixels((4, 0), corners)[0] > x
    assert to_pixels((0, 4), corners)[1] < y


def test_each_door_status_has_its_own_colour():
    # A-B is open, B-D was open and is now locked, A-C has been seen but not tried.
    world = replay([see(0, "A"), see(1, "B", move="E"), see(2, "D", move="N"),
                    see(3, "C", move="W"), see(4, "D", move="E"), see(5, "D", locked="S")])
    image = draw_map(world, 5)
    assert colour_between(world, image, ("A", "E"), ("B", "W")) == DOOR_COLOURS["open"]
    assert colour_between(world, image, ("B", "N"), ("D", "S")) == DOOR_COLOURS["blocked"]
    assert colour_between(world, image, ("A", "N"), ("C", "S")) == DOOR_COLOURS["unknown"]
    assert len(set(DOOR_COLOURS.values())) == 3


def test_visited_glimpse_is_not_drawn_twice():
    start = [see(0, "A"), see(1, "A", glimpses={"E": ["sofa"]})]
    assert [g["id"] for g in unvisited_glimpses(replay(start))] == ["glimpse_1"]
    visited = replay(start + [see(2, "B", move="E")])
    assert "glimpse_1" in visited["glimpsed_rooms"]
    assert unvisited_glimpses(visited) == []


def test_moved_object_is_marked_in_its_old_room():
    start = [see(0, "A", CUP, TABLE), see(1, "A", TABLE)]
    missing = " ".join(text for text, _ in room_lines(replay(start), "A"))
    assert "? cup_1" in missing and "missing since step 1" in missing
    world = replay(start + [see(2, "B", CUP, TABLE, move="E")])
    old_room = " ".join(text for text, _ in room_lines(world, "A"))
    assert "X cup_1 was here" in old_room
    assert "last seen step 0" in old_room and "now in B" in old_room
    assert "inferred" not in old_room  # it was seen there, so nothing was guessed
    assert [text for text, _ in room_lines(world, "B")] == ["cup_1 (inferred 0.8)", "table_2"]


def test_inferred_label_follows_the_identity():
    steps = [see(0, "A", CUP, TABLE), see(1, "A", TABLE), see(2, "B", CUP, move="E"), see(3, "B")]
    known = [text for text, _ in room_lines(replay(steps[:1]), "A")]
    assert known == ["cup_1", "table_1"]
    missing = [text for text, _ in room_lines(replay(steps), "B")]
    assert missing == ["? cup_1 (inferred 0.8)", "   missing since step 3"]
    moved_twice = replay(steps + [see(4, "D", CUP, move="N")])
    assert [text for text, _ in room_lines(moved_twice, "D")] == ["cup_1 (inferred 0.64)"]
