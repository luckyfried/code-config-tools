"""The skill sets the floor a finished game shows, keeps a one-fix ask to its one event, gives Phaser recipes beside the
Godot and Unity ones, and ends with a feel check the agent runs (input latency, a visible response to every action, a
readable game over) and the fix loop."""

import re
import unittest
from pathlib import Path

KIT = Path(__file__).resolve().parents[1]
SKILL = KIT / "SKILL.md"

TRIGGERS = [
    "game feel, juice, \"make it feel good/punchy\", screen shake, hit stop, screen freeze, easing, squash and stretch, impact frames",
    "feedback/polish on hits, jumps, pickups, and deaths",
]


def body():
    return SKILL.read_text()


def section(title):
    parts = body().split(f"\n## {title}\n", 1)
    return " ".join(parts[1].split("\n## ", 1)[0].split()) if len(parts) == 2 else ""


def pattern(number):
    parts = body().split(f"\n### {number}. ", 1)
    return parts[1].split("\n### ", 1)[0].split("\n## ", 1)[0] if len(parts) == 2 else ""


def phaser_blocks():
    return re.findall(r"```js\n(.*?)```", body(), re.S)


class TheFeelCheck(unittest.TestCase):
    def test_the_check_measures_the_three_things(self):
        text = section("The feel check (required before you report)")
        self.assertTrue(text, "the section \"The feel check (required before you report)\" is missing")
        self.assertIn("**Input answers at once.**", text)
        self.assertIn("within 100 ms of a key going down", text)
        self.assertIn("**Every action shows.**", text)
        self.assertIn("within 0.2 s", text)
        self.assertIn("**The game over reads.**", text)
        self.assertIn("at least 14 px tall", text)

    def test_a_phaser_game_runs_the_play_check_and_loops_until_it_passes(self):
        text = section("The feel check (required before you report)")
        command = re.search(r"node S/(\S+play-check\.mjs) index\.html", text)
        self.assertTrue(command, "the feel check does not name the play check command")
        script = (KIT / command.group(1)).resolve()
        self.assertTrue(script.is_file(), f"{command.group(1)} does not resolve from this skill")
        self.assertIn('No line under "Feel" may say FAIL.', text)
        self.assertIn("run the check again", text)
        for line in ["keys answered in", "the crash shows", "every pickup shows", "the game over says"]:
            self.assertIn(line, script.read_text(), f"the play check has no feel line \"{line}\"")

    def test_other_engines_measure_the_same_three(self):
        text = section("The feel check (required before you report)")
        self.assertIn("For Godot, Unity, or another engine, measure the same three", text)
        self.assertIn("report the numbers you measured", text)

    def test_the_workflow_requires_the_check(self):
        workflow = section("Core workflow")
        self.assertIn("Run the feel check, fix what fails, and run it again until it passes.", workflow)
        self.assertIn("Never report the feel as untested.", workflow)

    def test_the_description_keeps_its_triggers(self):
        match = re.search(r"^description: >\n(.*?)\n---", body(), re.S | re.M)
        text = " ".join(match.group(1).split())
        self.assertLessEqual(len(text), 1024)
        for phrase in TRIGGERS:
            self.assertIn(phrase, text)
        self.assertIn("feel check", text)



class WhatAFinishedGameShows(unittest.TestCase):
    def test_the_floor_and_the_one_fix_rule_come_before_the_technique(self):
        text = body()
        for title in ["What a finished game shows", "When the ask is one fix"]:
            self.assertIn(f"\n## {title}\n", text, f"the section \"{title}\" is missing")
            self.assertLess(text.index(f"\n## {title}\n"), text.index("\n## Core principle"))

    def test_hits_and_pickups_answer_in_layers_and_the_crash_gets_the_large_tier(self):
        text = section("What a finished game shows")
        self.assertIn("at least as much feedback as a developer builds without being asked", text)
        self.assertIn("the floor, not the ceiling", text)
        self.assertIn("**Every hit and every pickup answers where it happened, in layers.**", text)
        self.assertIn("A number changing in the corner is not an answer", text)
        self.assertIn("**A crash, a death, or a big impact gets the large tier:** a flash, a strong shake, and a hit-stop", text)
        self.assertIn("None of them is required of every game.", text)

    def test_the_feel_check_folds_the_floor_into_every_action_shows(self):
        text = section("The feel check (required before you report)")
        self.assertIn('the layered answer "What a finished game shows" names', text)
        self.assertEqual(text.count("**"), 6, "the feel check keeps its three checks and adds no second list")

    def test_no_effect_is_sized_for_a_camera(self):
        self.assertNotIn("films the game", body())


class WhenTheAskIsOneFix(unittest.TestCase):
    def test_only_the_named_event_changes_and_every_passing_line_still_passes(self):
        text = section("When the ask is one fix")
        self.assertIn("Change only the event the ask names.", text)
        for kept in ["the simulation", "the controls", "the scenes", "every other event"]:
            self.assertIn(kept, text)
        self.assertIn("every line that passed before still passes", text)
        self.assertIn("Report only the changed event", text)

    def test_the_workflow_reads_the_ask_first(self):
        self.assertTrue(section("Core workflow").startswith("1. **Read the ask.**"))


class PhaserRecipes(unittest.TestCase):
    MARKERS = {
        "the pop": ["this.tweens.add(", "ease: 'Back.easeOut'", "alpha: 0"],
        "debris and bursts": ["this.add.particles(", ".explode(count, x, y)"],
        "the trail": ["follow: target"],
        "shake and flash": ["cam.shake(", "cam.flash("],
        "the hit-stop": ["loop.sleep()", "setTimeout(", "loop.resetDelta()", "loop.wake()"],
        "Phaser 3 and Phaser 4 where they differ": ["setTintFill", "Phaser.TintModes.FILL"],
    }

    def test_each_recipe_is_there(self):
        code = "\n".join(phaser_blocks())
        for recipe, markers in self.MARKERS.items():
            for marker in markers:
                self.assertIn(marker, code, f"the Phaser recipe for {recipe} has no {marker}")

    def test_every_phaser_block_names_its_version(self):
        blocks = phaser_blocks()
        self.assertGreaterEqual(len(blocks), 5)
        for block in blocks:
            self.assertRegex(block.splitlines()[0], r"^// Phaser [34]")

    def test_the_recipes_sit_beside_the_godot_ones(self):
        for number in [1, 2, 3, 5]:
            text = pattern(number)
            self.assertIn("```gdscript", text, f"pattern {number} has no Godot snippet")
            self.assertIn("```js", text, f"pattern {number} has no Phaser snippet")


if __name__ == "__main__":
    unittest.main()
