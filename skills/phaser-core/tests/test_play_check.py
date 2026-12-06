"""The play check plays a game the way a first-time player does and says what failed; the skill makes it a required step.

The browser tests need node, Playwright with its Chromium, and a Phaser build: PHASER_JS names a phaser.min.js, or node
resolves phaser/dist/phaser.min.js. When one is missing they are skipped with the reason.
"""

import json
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

KIT = Path(__file__).resolve().parents[1]
SCRIPT = KIT / "scripts" / "play-check.mjs"
SKILL = KIT / "SKILL.md"
REFERENCE = KIT / "references" / "play-check.md"
FIXTURES = Path(__file__).resolve().parent / "fixtures"
NODE = shutil.which("node")

TRIGGERS = [
    "Use when building or debugging a Phaser game",
    "Phaser, Phaser.Game, Phaser.Scene, preload/create/update, this.load, this.add, or scene transitions",
    "loads Phaser from a script tag (vendor/phaser.min.js, a CDN phaser.min.js)",
    "For Arcade Physics movement/collisions use phaser-arcade-physics",
]


def description():
    text = SKILL.read_text()
    match = re.search(r"^description: >\n(.*?)\n---", text, re.S | re.M)
    return " ".join(match.group(1).split()) if match else ""


def find_phaser():
    named = os.environ.get("PHASER_JS")
    if named and Path(named).is_file():
        return Path(named)
    if NODE:
        found = subprocess.run(
            [NODE, "-e", "process.stdout.write(require.resolve('phaser/dist/phaser.min.js'))"],
            capture_output=True,
            text=True,
            cwd=KIT,
        )
        if found.returncode == 0 and found.stdout:
            return Path(found.stdout)
    return None


def node_eval(body):
    """Runs `body` with the play check's module imported as `m`; returns what it prints as JSON."""
    code = f"import({json.dumps(SCRIPT.as_uri())}).then((m) => {{ {body} }}).catch((e) => {{ console.error(e); process.exit(3); }});"
    run = subprocess.run([NODE, "-e", code], capture_output=True, text=True, timeout=60)
    if run.returncode != 0:
        raise AssertionError(run.stderr)
    return json.loads(run.stdout)


class TheSkillMakesTheCheckRequired(unittest.TestCase):
    def test_the_script_ships_and_runs_as_a_command(self):
        self.assertTrue(SCRIPT.is_file(), "scripts/play-check.mjs is missing")
        self.assertTrue(os.access(SCRIPT, os.X_OK), "scripts/play-check.mjs is not executable")
        self.assertTrue(SCRIPT.read_text().startswith("#!/usr/bin/env node\n"))

    def test_the_workflow_requires_the_check_before_reporting(self):
        body = SKILL.read_text()
        self.assertIn("## The play check (required before you report)", body)
        self.assertIn("node S/scripts/play-check.mjs index.html", body)
        workflow = body.split("## Core workflow", 1)[1].split("\n## ", 1)[0]
        self.assertRegex(workflow, r"Play it with the play check, fix what it names, and run it again until it\s+passes")
        self.assertIn("Never report the play as untested.", body)
        self.assertIn("Run the check again, and repeat until it prints \"Every check passed.\"", body)

    def test_the_reference_explains_every_line(self):
        self.assertIn("`references/play-check.md`", SKILL.read_text())
        reference = REFERENCE.read_text()
        for line in [
            "Enter started the game",
            "the player was still alive 5 s after the start",
            "pickups collected in the first 5 s",
            "restarted the game after the game over",
            "every text fits inside the canvas",
            "the console stayed free of errors",
            "keys answered in N ms",
            "the crash shows",
            "every pickup shows",
            "the game over says",
        ]:
            self.assertIn(line, reference)

    def test_the_description_keeps_its_triggers_and_names_the_check(self):
        text = description()
        self.assertLessEqual(len(text), 1024)
        for phrase in TRIGGERS:
            self.assertIn(phrase, text)
        self.assertIn("play check", text)


@unittest.skipUnless(NODE, "node is not installed")
class TheCheckReadsARun(unittest.TestCase):
    def test_a_scene_that_shuts_down_ends_the_run(self):
        self.assertTrue(SCRIPT.is_file(), "scripts/play-check.mjs is missing")
        events = node_eval(
            "const f = (t, st) => ({ t, key: 'play', st, live: true, pid: 1, x: 100, y: 100, c: { gold: ['pickup', t > 500 ? 1 : 0] } });"
            "console.log(JSON.stringify(m.timeline([f(0, 5), f(400, 5), f(600, 5), f(900, 8)], 0)));"
        )
        self.assertEqual([e["kind"] for e in events], ["pickup", "stop"])
        self.assertEqual(events[1]["t"], 900)
        self.assertIn("shut down", events[1]["why"])

    def test_text_cut_by_the_canvas_edge_in_two_samples_is_clipped(self):
        self.assertTrue(SCRIPT.is_file(), "scripts/play-check.mjs is missing")
        got = node_eval(
            "const geo = { l: 0, t: 0, w: 800, h: 600, vw: 800, vh: 600, W: 800, H: 600 };"
            "const at = (t, l) => ({ t, items: [{ text: 'GOLD 0', l, r: l + 90, t: 16, b: 44 }] });"
            "console.log(JSON.stringify([m.clippedTexts([at(0, -45), at(250, -45)], geo), m.clippedTexts([at(0, -45), at(250, 16)], geo)]));"
        )
        self.assertEqual(got[0]["list"], [{"text": "GOLD 0", "where": "the canvas's left edge", "px": 45}])
        self.assertEqual(got[1]["list"], [])

    def test_a_key_is_answered_when_the_velocity_leaves_its_course(self):
        self.assertTrue(SCRIPT.is_file(), "scripts/play-check.mjs is missing")
        got = node_eval(
            "const f = (t, vx) => ({ t, key: 'play', st: 5, live: true, pid: 1, x: 0, y: 0, vx, vy: 0, look: 'a', pose: 'p', tw: 0, pa: 0, tx: 1, fx: false });"
            "const keys = [{ t: 40, code: 'ArrowRight', down: true }, { t: 90, code: 'ArrowUp', down: true }];"
            "const rows = m.keyAnswers(keys, [f(0, 0), f(16, 0), f(33, 0), f(50, 0), f(66, 160), f(83, 160), f(100, 160), f(116, 160)], 0, 1000);"
            "console.log(JSON.stringify(Object.fromEntries(rows)));"
        )
        self.assertEqual(got["ArrowRight"]["answered"], 1)
        self.assertEqual(got["ArrowRight"]["ms"], [26])
        self.assertEqual(got["ArrowUp"]["answered"], 0)

    def test_it_says_how_to_call_it_and_refuses_a_missing_page(self):
        self.assertTrue(SCRIPT.is_file(), "scripts/play-check.mjs is missing")
        bare = subprocess.run([NODE, str(SCRIPT)], capture_output=True, text=True, timeout=60)
        self.assertEqual(bare.returncode, 2)
        self.assertIn("usage: node play-check.mjs", bare.stderr)
        missing = subprocess.run([NODE, str(SCRIPT), "no-such-game.html"], capture_output=True, text=True, timeout=60)
        self.assertEqual(missing.returncode, 2)
        self.assertIn("cannot run", missing.stderr)


@unittest.skipUnless(NODE, "node is not installed")
class TheCheckPlaysFixtureGames(unittest.TestCase):
    """Five plays of the jetpack fixture at once: the pilot that dies, the one that survives, a sloppy one, and a title that waits for Space."""

    RUNS = {
        "pilot-dies": ("pilot-dies", []),
        "pilot-survives": ("pilot-survives", []),
        "sloppy": ("sloppy", []),
        "space-start": ("space-start", []),
        "space-start-on-space": ("space-start", ["--start", "Space"]),
    }

    @classmethod
    def setUpClass(cls):
        cls.results = {}
        cls.skip = None
        cls.dir = None
        if not SCRIPT.is_file():
            return
        phaser = find_phaser()
        if not phaser:
            cls.skip = "no Phaser build: set PHASER_JS to a phaser.min.js"
            return
        cls.dir = Path(tempfile.mkdtemp(prefix="play-check-test-"))
        for name in {fixture for fixture, _ in cls.RUNS.values()}:
            game = cls.dir / name
            (game / "vendor").mkdir(parents=True)
            shutil.copyfile(FIXTURES / f"{name}.html", game / "index.html")
            shutil.copyfile(FIXTURES / "jetpack.js", game / "jetpack.js")
            shutil.copyfile(phaser, game / "vendor" / "phaser.min.js")

        def play(item):
            run, (fixture, args) = item
            shots = cls.dir / "shots" / run
            done = subprocess.run(
                [NODE, str(SCRIPT), str(cls.dir / fixture), "--shots", str(shots), *args],
                capture_output=True,
                text=True,
                timeout=240,
            )
            return run, done

        with ThreadPoolExecutor(max_workers=len(cls.RUNS)) as pool:
            cls.results = dict(pool.map(play, cls.RUNS.items()))
        for done in cls.results.values():
            if done.returncode == 2 and "cannot run" in done.stderr:
                cls.skip = done.stderr.strip().splitlines()[0]

    @classmethod
    def tearDownClass(cls):
        if cls.dir:
            shutil.rmtree(cls.dir, ignore_errors=True)

    def result(self, run):
        self.assertTrue(SCRIPT.is_file(), "scripts/play-check.mjs is missing")
        if self.skip:
            self.skipTest(self.skip)
        done = self.results[run]
        return done.returncode, done.stdout + done.stderr

    def test_a_pilot_that_dies_within_two_seconds_fails(self):
        rc, out = self.result("pilot-dies")
        self.assertEqual(rc, 1, out)
        died = re.search(r"FAIL  the player died (\d+\.\d) s after the start", out)
        self.assertTrue(died, out)
        self.assertLess(float(died.group(1)), 2.0, out)
        self.assertIn("phaser-arcade-physics, \"The first seconds\"", out)
        self.assertIn("FAIL  no pickup was collected in the first 5 s", out)
        self.assertIn("Fix them and run the check again", out)

    def test_a_pilot_that_survives_passes(self):
        rc, out = self.result("pilot-survives")
        self.assertEqual(rc, 0, out)
        for line in [
            "ok    Enter started the game",
            "ok    the player was still alive 5 s after the start",
            "started a new run after the game over, with the counts back where a run begins",
            "ok    every text fits inside the canvas",
            "ok    keys answered in",
            "ok    the crash shows",
            "ok    every pickup shows",
            "ok    the game over says \"CRASHED\"",
            "Every check passed.",
        ]:
            self.assertIn(line, out)
        self.assertRegex(out, r"ok    \d+ pickups? collected in the first 5 s")
        self.assertNotIn("FAIL", out)

    def test_a_sloppy_game_fails_each_defect_in_plain_words(self):
        rc, out = self.result("sloppy")
        self.assertEqual(rc, 1, out)
        self.assertIn("ok    the player was still alive 5 s after the start", out)
        self.assertRegex(out, r"FAIL  HUD text is cut off: \"GOLD \d\" runs \d+ px past the canvas's left edge")
        self.assertRegex(out, r"FAIL  the run started over by itself after the game over, but it kept gold \d+ from the last one")
        self.assertIn("Reset run state in init(), not in the constructor.", out)
        self.assertRegex(out, r"FAIL  \d+ of \d+ pickups showed nothing but the count changing")
        self.assertIn("FAIL  the crash showed nothing", out)
        self.assertIn("FAIL  no game over message", out)

    def test_a_title_that_waits_for_space_fails_on_enter(self):
        rc, out = self.result("space-start")
        self.assertEqual(rc, 1, out)
        self.assertIn("FAIL  Enter did not start the game", out)
        self.assertIn("the screen is still the scene \"title\"", out)

    def test_the_start_key_follows_the_request(self):
        rc, out = self.result("space-start-on-space")
        self.assertEqual(rc, 0, out)
        self.assertIn("ok    Space started the game", out)

    def test_it_saves_the_screenshots_it_names(self):
        rc, out = self.result("pilot-survives")
        self.assertEqual(rc, 0, out)
        shots = self.dir / "shots" / "pilot-survives"
        for name in ["title", "play-1s", "play-3s", "play-5s", "game-over", "restart", "phone"]:
            self.assertTrue((shots / f"{name}.png").is_file(), name)


if __name__ == "__main__":
    unittest.main()
