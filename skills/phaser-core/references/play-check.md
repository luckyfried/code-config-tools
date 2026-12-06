# The play check, line by line

`scripts/play-check.mjs` plays a Phaser game in a headless Chromium and prints one line per
check: `ok`, `FAIL`, or `note`. A game is not done while a line says FAIL. This page says
what each line measures, how the check reads the game, and the usual fix.

## How the check reads a game

- **The game.** The check finds a game made from a Phaser loaded by a script tag as it
  boots. A bundled game is found when the page sets `window.game` to it.
- **The player.** The play scene is the scene with a `player` field holding an object
  (`--player <field>` names another field, such as `paddle` or `ship`). The check reads its
  position, its Arcade body's velocity, its scale, angle, alpha, tint, and frame.
- **The counters.** Numeric fields of the play scene, its data manager, and the game's
  registry, read by name: `lives`, `hearts`, `hp`, `health` are lives; `coins`, `gold`,
  `gems`, `stars`, `candy`, `scrap`, and the like are pickups; `score` and `points` are the
  score. A group named for a pickup (`this.coins = this.physics.add.group()`) counts its
  active members. Pickups are counted from a pickup counter when there is one, else from a
  pickup group, else from the score.
- **The end of a run.** A run has ended when the play scene stops, sleeps, or pauses; when
  the player is destroyed or its body switched off; when physics is paused; when the scene
  or the player sets a flag such as `gameOver`, `dead`, `crashed`, or `over` to true (or
  `alive` to false); when a new player object replaces the old one; or when the player is
  put back where the run began. A lives counter that drops is a death too.
- **The play.** A click on the canvas, the start key, then three rounds of: hold the
  right arrow (or `--hold KEY`) for about a second while tapping Space, the up arrow, and
  Space 0.35 s apart, then hold the left arrow for 0.4 s. That is about 5.5 s, the same keys
  the recorded film presses.
- **The game over.** After the play, the check taps Space every 2 s and nothing else,
  until the run ends or 10 s pass with no life lost (40 s at most). When the run has not
  ended, it calls the play scene's own `gameOver()` (or `endGame()`, `die()`, `crash()`,
  and similar), else its `loseLife()` (or `loseBall()`, `hurt()`, `takeDamage()`) until the
  lives run out. Then it tries Enter, Space, R, and a click, in that order.

## The lines

| Line | What it measures | The usual fix |
|---|---|---|
| `Enter started the game` | The start key takes the title to a running play scene within 2 s. | Start the run on Enter and on a click, as well as any key the title names: `this.input.keyboard.once('keydown-ENTER', go)` and `this.input.once('pointerdown', go)`. Make the title say Enter. |
| `the player was still alive 5 s after the start` | No death, life lost, or reset before 5 s, while the keys above are pressed. | Tune the first seconds (phaser-arcade-physics, "The first seconds"): gentler gravity, a press that lifts rather than a hold, a solid ceiling, the first obstacle 3 s or more away, or gravity that starts with the first key. |
| `pickups collected in the first 5 s` | A pickup counter rose (or a pickup group lost a member) before 5 s. | Put the first pickups on the path the player takes in the first seconds, in reach of the held key. Keep the count in a field named for it (`this.gold`), so the check and the reader both see it. |
| `restarted the game after the game over` | A game over comes, a key or a click starts a new run, and the new run's counts are back where the first run began. | Restart on Enter, Space, and a click, and say so on the game over screen. Reset run state (`this.gold = 0`, `this.lives = 3`) in `init()`, which runs on every start, never in the constructor, which runs once. |
| `every text fits inside the canvas` | Every visible text sits inside the canvas, and inside the window, in a 1440x900 window and on a 390x844 phone, across two samples in a row. | Set the text's origin and position so the whole of it is inside (`setOrigin(0, 0)` at x 16 for a left HUD; `setOrigin(1, 0)` at `width - 16` for a right one). Give the game `scale: { mode: Phaser.Scale.FIT, autoCenter: Phaser.Scale.CENTER_BOTH }` so the window never cuts the canvas. |
| `the console stayed free of errors` | No page error and no console error from load to the end. The page may ask no other site for anything: the check's browser, like the film's, is offline. | Fix the error the line quotes. Put fonts, Phaser, and assets in the project folder and load them from there. |
| `keys answered in N ms` | For each key the play pressed while the run was on, the quickest time from the key going down to the player's velocity, position, pose, or look changing, or to feedback starting; the median across keys must be 100 ms or less. A key that never answers is a note. | Set velocity on the frame the key goes down (`setVelocityX`, a jump impulse), not through a slow ramp. Give the up arrow and Space the main action. |
| `the crash shows` | A tween, more live particles, a camera shake, flash, or fade, a new text, or a change to the player's look starts within 0.4 s of the death. | Shake the camera, flash, burst particles, tint the player (game-feel). |
| `every pickup shows` | Each pickup brings feedback within 0.2 s, beyond the count changing. | A pop on the pickup, a burst, or a +1 that floats up and fades (game-feel). |
| `the game over says` | A new text at least 14 px tall, inside the canvas, is up 0.5 s after the run ends. A run that starts over at once with no word fails. | Show the game over with the score and the key that plays again: "CRASHED - GOLD 3 - press Enter to fly again". |

## When the check cannot read the game

- **"no Phaser game was found"**: the game is bundled and not on `window`. Add
  `window.game = game` where the game is made.
- **"no running scene has a "player" field"**: pass `--player <field>`, or keep the player
  in `this.player`.
- **"found nothing to collect"**: name the count for the thing collected, or pass
  `--no-pickups` when the game has nothing to collect.
- **"no game over came"**: give the play scene a `gameOver()` that ends the run (a scene
  start, a pause, or `this.gameOver = true`); the check calls it.
- **Exit 2, "cannot run"**: Playwright or its Chromium is missing. Point `NODE_PATH` or
  `--playwright` at the installed one, or run `npx playwright install chromium`.
