"""The skill tunes the first seconds so a player pressing from the start survives, and requires the play check."""

import re
import unittest
from pathlib import Path

KIT = Path(__file__).resolve().parents[1]
SKILL = KIT / "SKILL.md"

TRIGGERS = [
    "Use when a Phaser game needs movement or collisions",
    "Arcade Physics, this.physics, setVelocity, collider, overlap, gravity, onFloor, or a platformer/top-down controller",
    "For game config, scenes, and the loader use phaser-core",
]


def body():
    return SKILL.read_text()


def section(title):
    parts = body().split(f"\n## {title}\n", 1)
    return " ".join(parts[1].split("\n## ", 1)[0].split()) if len(parts) == 2 else ""


class TheFirstSeconds(unittest.TestCase):
    def test_the_section_gives_the_arithmetic(self):
        text = section("The first seconds")
        self.assertTrue(text, "the section \"The first seconds\" is missing")
        for rule in ["d = ½·g·t²", "g ≤ 2·h", "v ≥ g·T/2", "The ceiling blocks; it never kills.", "speed × 3", "gravity at 0 until the first key"]:
            self.assertIn(rule, text)

    def test_the_worked_example_matches_its_arithmetic(self):
        text = section("The first seconds")
        tap, gap, g_bad, thrust_bad, g_good, v, h = 0.12, 0.35, 900, 1400, 500, 260, 260
        period = tap + gap
        self.assertIn(f"{(thrust_bad - g_bad) * tap:.0f} px/s of lift", text)
        self.assertIn(f"{g_bad * gap:.0f} px/s of fall", text)
        climb = v * period - 0.5 * g_good * period**2
        self.assertIn(f"climbs {climb:.0f} px over the next {period:.2f} s", text)
        pause = 0.87
        self.assertIn(f"a {pause} s pause still ends {v * pause - 0.5 * g_good * pause**2:.0f} px higher", text)
        self.assertIn(f"takes {(2 * h / g_good) ** 0.5:.1f} s to fall the {h} px", text)
        self.assertIn(f"`v` is at least {g_good * period / 2:.0f}", text)
        self.assertIn(f"`g` is {2 * h} or less", text)
        self.assertIn("`gravity.y = 900`", text)
        self.assertIn("`gravity.y = 500`, a press sets `velocityY = -260`", text)

    def test_the_workflow_requires_the_play_check(self):
        workflow = section("Core workflow")
        self.assertIn("Tune the first seconds", workflow)
        self.assertIn("Play it with phaser-core's play check before you report", workflow)
        self.assertIn("never report the play as untested", workflow)
        command = re.search(r"node S/(\S+play-check\.mjs) index\.html", workflow)
        self.assertTrue(command, "the workflow does not name the play check command")
        self.assertTrue((KIT / command.group(1)).resolve().is_file(), f"{command.group(1)} does not resolve from this skill")

    def test_the_description_keeps_its_triggers(self):
        match = re.search(r"^description: >\n(.*?)\n---", body(), re.S | re.M)
        text = " ".join(match.group(1).split())
        self.assertLessEqual(len(text), 1024)
        for phrase in TRIGGERS:
            self.assertIn(phrase, text)
        self.assertIn("first seconds", text)


if __name__ == "__main__":
    unittest.main()
