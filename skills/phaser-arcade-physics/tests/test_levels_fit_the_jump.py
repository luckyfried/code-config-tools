"""The skill fits a level to the player's real jump, and a request to fit levels to the jump opens it."""

import re
import unittest
from pathlib import Path

KIT = Path(__file__).resolve().parents[1]
SKILL = KIT / "SKILL.md"
ROW_CAP = 200


def body():
    return SKILL.read_text()


def description():
    match = re.search(r"^description: >\n(.*?)\n---", body(), re.S | re.M)
    return " ".join(match.group(1).split()) if match else ""


def first_sentence(text):
    match = re.search(r"[.?!](?= |$)", text)
    return text[: match.end()] if match else text


def section(title):
    parts = body().split(f"\n## {title}\n", 1)
    return " ".join(parts[1].split("\n## ", 1)[0].split()) if len(parts) == 2 else ""


class LevelsThatFitTheJump(unittest.TestCase):
    def test_the_routing_row_names_levels_and_the_jump(self):
        row = first_sentence(description())
        self.assertLessEqual(len(row), ROW_CAP, f"the toolkit table cuts the row at {ROW_CAP} characters: {row}")
        self.assertIn("level", row)
        self.assertIn("jump", row)

    def test_the_description_claims_a_level_that_has_to_fit_the_jump(self):
        text = description()
        self.assertLessEqual(len(text), 1024)
        self.assertIn("level sketches", text)
        self.assertIn("fit how the player jumps", text)

    def test_the_section_gives_the_reach_and_the_path(self):
        text = section("Levels that fit the jump")
        self.assertTrue(text, "the section \"Levels that fit the jump\" is missing")
        for rule in [
            "v²/(2·g)",
            "s·2·v/g + w",
            "70%",
            "A run of spikes in the floor is a gap",
            "crossable from the ground the player is running on",
            "only from the far end of one raised ledge",
            "s × 3",
            "add flat ground before it",
            "change the level, never the movement",
        ]:
            self.assertIn(rule, text)

    def test_a_route_search_is_not_the_proof(self):
        text = section("Levels that fit the jump")
        self.assertIn("A search that finds a route to the goal proves the goal can be reached", text)
        self.assertIn("play-check.mjs", text)
        self.assertIn("--player", text)

    def test_the_worked_example_matches_its_arithmetic(self):
        text = section("Levels that fit the jump")
        s, v, g, w, tile = 200, 450, 1200, 28, 32
        peak = v * v / (2 * g)
        self.assertIn(f"`{v}² / (2·{g})` = {peak:.0f} px", text)
        self.assertIn(f"a 2-tile step ({2 * tile} px) is fine; a 3-tile one ({3 * tile} px) is a wall", text)
        self.assertLess(2 * tile, peak)
        self.assertGreater(3 * tile, peak)
        reach = s * 2 * v / g + w
        self.assertIn(f"`{s} · 2·{v}/{g} + {w}` = {reach:.0f} px", text)
        comfortable = 0.7 * reach
        fits = int(comfortable // tile)
        self.assertIn(f"{reach / tile:.1f} tiles with a perfect jump; a required gap {comfortable:.0f} px, so {fits} tiles", text)
        self.assertIn(f"`{s} · 3` = {s * 3} px", text)
        self.assertIn(f"{s * 3 / tile:.0f} tiles of ground from the spawn", text)

    def test_the_workflow_sends_a_level_to_the_section(self):
        self.assertIn("Levels that fit the jump", section("Core workflow"))


if __name__ == "__main__":
    unittest.main()
