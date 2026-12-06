---
name: game-feel
description: >
  Add "juice" and game feel that makes actions satisfying — screen shake, hit-stop/freeze
  frames, tweened/eased motion, squash & stretch, knockback, and layered audio-visual
  feedback — as engine-neutral techniques that pair with the detected engine's tween,
  particle, and camera APIs. Use when the user mentions game feel, juice, "make it feel
  good/punchy", screen shake, hit stop, screen freeze, easing, squash and stretch, impact
  frames, or feedback/polish on hits, jumps, pickups, and deaths. Ends with a feel
  check run by playing: input answers within 100 ms, every action shows, and the
  game over reads.
---

Adapted from gamedev-skills/awesome-gamedev-agent-skills (Apache-2.0); see LICENSE and NOTICE.

# Game feel (juice)

The difference between a mechanic that *works* and one that feels *good* is feedback: the
layered, slightly-exaggerated response an action provokes. This skill covers the engine-
neutral techniques — screen shake, hit-stop, easing, squash & stretch, knockback, and stacked
feedback — and tells you how to apply them without burying the underlying simulation. It
**adds polish on top of** an existing mechanic; it does not implement the mechanic.

## When to use

- Use when an action (hit, jump, dash, pickup, death, button press) is mechanically correct
  but feels weak, weightless, or unsatisfying, and you want it to feel responsive and punchy.
- Use to add screen shake, hit-stop/freeze frames, eased motion, squash & stretch, knockback,
  flashes, or to layer multiple feedback channels onto one event.
- Use to decide *how much* juice is enough and where it crosses into noise.

**When *not* to use:** for the raw controller math (jump height, coyote time) use the
`platformer` genre and the engine movement skill. For camera *follow/deadzone/orbit* framing
use `camera-systems` (this skill only triggers the shake). For mixing, ducking, and adaptive
music use `audio-design`. For shader-based dissolves/flashes use `shader-programming` and the
engine shader skill. For the concrete tween/particle node APIs in Godot and Unity, use the
engine animation skill (`godot-animation`, `unity-animation`); the Phaser calls are in the
patterns below.

## What a finished game shows

A game built with this skill shows at least as much feedback as a developer builds without
being asked for it. The checks below are the floor, not the ceiling. Run them by looking at
your own game before you finish: open the play check's screenshots (the play at 1, 3, and 5 s,
and the game over), and take one of your own just after a hit when none of them caught one.

- **Every hit and every pickup answers where it happened, in layers.** A pop that rises and
  fades at the spot (a `+10`, a squash of the thing hit), debris or a burst of particles in
  the color of what broke or was taken, and a flash or a shake sized to the event's tier. A
  number changing in the corner is not an answer, and nothing that breaks or is taken
  vanishes in one frame.
- **A crash, a death, or a big impact gets the large tier:** a flash, a strong shake, and a
  hit-stop, then the game over or the next life.
- **The genre's own channels are weighed.** A trail behind a fast ball or ship, motion behind
  the title (drifting stars, bubbles, light shafts), squash on a landing, lives drawn as
  icons, a best score on the game over: choose the ones this game's look and pace call for.
  None of them is required of every game.

A frame where a hit leaves nothing behind on a flat board means the game is not finished.

## When the ask is one fix

When the person asks for one fix ("the pickups feel dead", "the hit has no punch"), the fix is
the feedback on that one event, and nothing else in the game moves.

- Change only the event the ask names. Leave the simulation (speeds, gravity, spawns,
  collisions), the controls, the scenes, and every other event as they are, even where "What
  a finished game shows" would add more.
- Run the play check before you change anything and keep its lines. Run it again after the
  fix, and confirm every line that passed before still passes.
- Report only the changed event: what it shows now, and the check's lines.

## Core principle: feedback is layered and exaggerated

One satisfying hit is usually **5–8 tiny responses firing together** within ~100 ms: a sound,
a particle burst, a brief hit-stop, a flash, a knockback, a small screen shake, and a number
popping up. Each is cheap; stacked, they read as "impact". Two rules keep it from becoming a
mess: **(1)** exaggerate *briefly* and return to rest (juice is transient, not a new resting
state); **(2)** scale juice to event importance — a footstep is not a boss death.

## Core workflow

1. **Read the ask.** A game you build, or a request to polish the whole game, gets "What a
   finished game shows" on every event. A request to fix one event follows "When the ask is
   one fix".
2. **Confirm the event hooks exist.** Juice attaches to discrete events: `on_hit`, `on_land`,
   `on_pickup`, `on_death`, `on_fire`. If the mechanic doesn't emit these, add them first.
3. **Pick feedback channels per event** from the menu (sound, particles, shake, hit-stop,
   flash, knockback, tween, number pop). Every hit and pickup starts from a pop, a burst, and
   a shake or flash for its tier; add until it reads, then stop.
4. **Make motion eased, not linear.** Route scale/position/UI changes through a tween with an
   ease (overshoot for "pop", ease-out for "settle"). Linear motion feels robotic.
5. **Reserve hit-stop and shake for impact.** They are the strongest, most abusable tools —
   short durations, scaled to importance, and never on routine actions.
6. **Keep feedback off the critical simulation.** Shake moves the *camera/visual*, not the
   body; hit-stop uses time scale or a real-time pause, not a gameplay-logic stall.
7. **Tune by importance tiers.** Define small/medium/large feedback presets and assign events
   to a tier, so the whole game's juice stays consistent and proportional.
8. **Run the feel check, fix what fails, and run it again until it passes.** Required
   before you report; see "The feel check" below. Never report the feel as untested.

## The feel check (required before you report)

The feel is done when three things hold for every action a player takes:

- **Input answers at once.** The player's motion, pose, or look, or a visible effect,
  changes within 100 ms of a key going down, for every key the game uses. Aim for the
  frame the key goes down.
- **Every action shows.** Each hit, pickup, jump, and death brings visible feedback within
  0.2 s, beyond a number changing: the layered answer "What a finished game shows" names for
  a hit or a pickup, the large tier for a crash or a death, and a tween or a change to the
  player's look for a jump. Confirm it in the screenshots, not only in the check's lines.
- **The game over reads.** When the run ends, text at least 14 px tall on screen says so,
  with the score and the key that plays again, and stays up until that key is pressed.

For a Phaser game, run phaser-core's play check, which plays the game in a headless
browser and measures all three. With `S` meaning this skill's folder (the directory
holding this SKILL.md):

```sh
node S/../phaser-core/scripts/play-check.mjs index.html
```

No line under "Feel" may say FAIL. Fix what a FAIL line names and run the check again
until none does; the check's options and its other lines are in phaser-core's
SKILL.md, "The play check".

For Godot, Unity, or another engine, measure the same three in a run of the game: log the
time each key goes down and the time of the first change it causes, trigger every event
(hit, pickup, jump, death) and confirm its feedback starts within 0.2 s and returns to
rest, and look at the game over screen at the game's smallest supported size. Fix what
falls short, measure again, and report the numbers you measured.

## Patterns

The Phaser snippets are methods of the play scene, called from `create()` and from collider
callbacks. They run on Phaser 4 and on Phaser 3.90; a comment names any line that differs.

### 1. Screen shake by decaying "trauma" (smooth, not a random jitter)

```gdscript
# Godot 4.7. Store trauma 0..1; shake = trauma^2 so small hits barely move, big hits punch.
# Drives a Camera2D OFFSET (the visual), never the player body. Decays every frame.
# Camera2D.ignore_rotation defaults to true, so set it false or the roll does nothing.
@export var decay := 1.2          # trauma lost per second
@export var max_offset := Vector2(12, 8)
@export var max_roll := 0.1       # radians
var trauma := 0.0
var _t := 0.0

func add_trauma(amount: float) -> void:
    trauma = clampf(trauma + amount, 0.0, 1.0)   # hits ADD; they don't reset

func _process(dt: float) -> void:
    if trauma <= 0.0: return
    trauma = maxf(trauma - decay * dt, 0.0)
    var shake := trauma * trauma                  # quadratic: gentle low, sharp high
    _t += dt * 30.0
    # Smooth pseudo-random via sampled noise/sin, NOT rand each frame (that buzzes).
    offset = Vector2(max_offset.x * shake * sin(_t * 1.7),
                     max_offset.y * shake * sin(_t * 2.3))
    rotation = max_roll * shake * sin(_t * 1.1)
# Unity 6.3 LTS: identical model on a CinemachineCamera via CinemachineBasicMultiChannelPerlin
# (set AmplitudeGain/FrequencyGain from trauma^2); for one-off impacts, CinemachineImpulseSource
# on the hitter + CinemachineImpulseListener on the camera — see camera-systems.
```

```js
// Phaser 4 and 3.90. The camera runs its own shake and flash. Intensity is a share of the
// view: 0.01 moves an 800 px view up to 8 px. A running shake ignores a new one unless the
// third argument (force) is true, so the large tier forces.
impact(tier) {
  const cam = this.cameras.main;
  if (tier === 'small') cam.shake(80, 0.003);
  if (tier === 'medium') cam.shake(140, 0.006);
  if (tier === 'large') {
    cam.shake(300, 0.014, true);
    cam.flash(200, 255, 255, 255, true);   // (r, g, b); 255, 70, 70 is a red hit flash
  }
}
```

### 2. Hit-stop / freeze frame (sell impact by briefly stopping time)

```gdscript
# Godot 4.7. Drop time scale, then restore after a REAL-TIME delay (unaffected by time_scale).
var _hit_stop_id := 0

func hit_stop(duration := 0.08, slow := 0.05) -> void:
    _hit_stop_id += 1
    var my_id := _hit_stop_id
    Engine.time_scale = slow
    # 4th arg ignore_time_scale=true → the timer still fires while the game is frozen.
    await get_tree().create_timer(duration, true, false, true).timeout
    if my_id == _hit_stop_id:       # a newer hit-stop owns the restore; don't cut it short
        Engine.time_scale = 1.0
```

```csharp
// Unity 6.3 LTS (C#). WaitForSecondsRealtime ignores Time.timeScale, so the timer still elapses.
IEnumerator HitStop(float duration = 0.08f, float slow = 0.05f) {
    Time.timeScale = slow;
    yield return new WaitForSecondsRealtime(duration);
    Time.timeScale = 1f;            // RIGHT: real-time wait. WRONG: WaitForSeconds (never resumes at scale 0)
}
```

```js
// Phaser 4 and 3.90. Phaser has no time scale for the whole game, so stop the game loop once
// the frame that shows the hit is drawn: that frame stays on screen, keys wait in their queue,
// and setTimeout, which runs on real time, starts the loop again.
hitStop(ms = 90) {
  const loop = this.game.loop;
  this.game.events.once('postrender', () => {
    loop.sleep();
    clearTimeout(this.hitStopTimer);     // a newer hit-stop owns the restart
    this.hitStopTimer = setTimeout(() => {
      loop.resetDelta();                 // the next frame does not play back the stopped time
      loop.wake();
    }, ms);
  });
}
```

### 3. Squash & stretch + overshoot via an eased tween (the "pop")

```gdscript
# Godot 4.7. Conserve volume: stretch one axis, squash the other, then spring back with overshoot.
func pop(node: Node2D) -> void:
    node.scale = Vector2(1.3, 0.7)                       # instant squash on the event
    var tw := create_tween()
    tw.tween_property(node, "scale", Vector2.ONE, 0.18) \
      .set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)   # BACK = overshoots past 1, settles
# RIGHT: ease back (TRANS_BACK/ELASTIC) for life. WRONG: linear tween → mechanical, dead.
```

```js
// Phaser 4 and 3.90. Squash what was hit, then spring past its resting scale (base) and settle.
pop(obj, base = 1) {
  obj.setScale(base * 1.3, base * 0.7);
  this.tweens.add({ targets: obj, scaleX: base, scaleY: base, duration: 180, ease: 'Back.easeOut' });
}

// Text at the spot that grows in, rises, and fades, kept inside the view so an edge hit is not cut.
popText(x, y, label, color = '#ffe066') {
  const v = this.cameras.main.worldView;
  x = Phaser.Math.Clamp(x, v.x + 40, v.right - 40);
  y = Math.max(y, v.y + 60);
  const t = this.add.text(x, y, label, { fontSize: '22px', fontStyle: 'bold', color,
    stroke: '#000000', strokeThickness: 4 }).setOrigin(0.5).setDepth(10).setScale(0.5);
  this.tweens.add({ targets: t, scale: 1, duration: 140, ease: 'Back.easeOut' });
  this.tweens.add({ targets: t, y: y - 40, alpha: 0, delay: 160, duration: 460,
    ease: 'Cubic.easeOut', onComplete: () => t.destroy() });
}

// What breaks or is taken swells and fades out instead of vanishing in one frame. Its body and
// its place in its group's count go at once; it stays drawn until the tween ends.
vanish(obj) {
  obj.body.enable = false;
  obj.setActive(false);
  this.tweens.add({ targets: obj, scaleX: obj.scaleX * 1.4, scaleY: obj.scaleY * 1.4, alpha: 0,
    duration: 140, ease: 'Quad.easeOut', onComplete: () => obj.destroy() });
}

// Phaser 4: a sprite, image, or text that was hit flashes white. In Phaser 3 the first line is
// sprite.setTintFill(0xffffff); Phaser 4 removed setTintFill, and calling it only logs an error.
flashWhite(sprite, ms = 80) {
  sprite.setTint(0xffffff).setTintMode(Phaser.TintModes.FILL);
  this.time.delayedCall(ms, () => sprite.clearTint());
}
```

### 4. Particles: debris, bursts, and a trail

Godot and Unity bind these to one-shot `GPUParticles2D` and `ParticleSystem.Emit` (see
`references/feedback-recipes.md`).

```js
// Phaser 4 and 3.90. Call setupParticles() in create(), so a restart gets fresh emitters.
setupParticles() {
  this.add.graphics().fillStyle(0xffffff).fillCircle(4, 4, 4).generateTexture('dot', 8, 8).destroy();
  this.bursts = {};
}

// Debris at the spot in the color of what broke. One emitter per color, because changing an
// emitter's tint recolors the pieces already in the air.
burst(x, y, color = 0xffffff, count = 14) {
  this.bursts[color] ??= this.add.particles(0, 0, 'dot', {
    speed: { min: 90, max: 260 }, lifespan: 450, scale: { start: 1, end: 0 },
    gravityY: 300, tint: color, emitting: false,
  }).setDepth(5);
  this.bursts[color].explode(count, x, y);
}

// A trail behind a fast ball or ship: short-lived dots from an emitter that follows it, drawn
// under it. Call trail.stop() when the ball is lost and trail.start() when it is served again.
addTrail(target, color = 0x88ccff) {
  return this.add.particles(0, 0, 'dot', {
    follow: target, frequency: 16, lifespan: 220, scale: { start: 0.8, end: 0 },
    alpha: { start: 0.6, end: 0 }, tint: color, blendMode: 'ADD',
  }).setDepth(target.depth).setBelow(target);
}
```

### 5. A feedback bundle scaled by importance (keep juice proportional)

```gdscript
# One call per event; the tier decides intensity so the whole game stays consistent.
func feedback(event_pos: Vector2, tier: String) -> void:
    match tier:
        "small":  AudioBus.play("tick");  Camera.add_trauma(0.15)
        "medium": AudioBus.play("hit");   Camera.add_trauma(0.4);  hit_stop(0.05); spawn_particles(event_pos, 6)
        "large":  AudioBus.play("boom");  Camera.add_trauma(0.8);  hit_stop(0.12); spawn_particles(event_pos, 30); flash_white(0.06)
```

```js
// Phaser 4 and 3.90, from the methods above. In a brick's collider callback:
//   this.feedback(brick.x, brick.y, 'medium', 0xff7a59, '+10'); this.vanish(brick);
feedback(x, y, tier, color = 0xffffff, label = '') {
  if (label) this.popText(x, y, label);
  this.burst(x, y, color, { small: 6, medium: 14, large: 40 }[tier]);
  this.impact(tier);
  if (tier === 'large') this.hitStop(100);
}
```

## Pitfalls

- **Shaking the player/body instead of the camera offset** desyncs collision and aim. Shake
  the camera (or a visual pivot), never the simulated transform.
- **Random offset every frame** buzzes like static. Drive shake from sampled noise/sin and a
  decaying trauma value so it's smooth and self-ending.
- **Hit-stop with `WaitForSeconds` / a scaled timer** never resumes (at time scale 0 the timer
  never advances). Use a real-time wait (`WaitForSecondsRealtime`, or Godot's
  `ignore_time_scale` timer).
- **A Phaser hit-stop through Arcade Physics.** `this.physics.pause()` in the middle of a run
  reads as the end of the run to the play check, and `world.timeScale`, once set back, runs
  every step it held in a single frame, so the bodies jump. Stop the game loop (pattern 2).
- **Hit-stop on every frame of a held attack** locks the game. Trigger it once per impact.
- **Overlapping hit-stops** (two hits 30 ms apart) let the first timer restore time scale in
  the middle of the second freeze. Let only the newest call restore it, as above.
- **Linear tweens everywhere** feel robotic. Ease almost everything; reserve overshoot
  (BACK/ELASTIC) for "pop" and ease-out for "settle".
- **Permanent exaggeration** (scale never returns, shake never decays) becomes the new normal
  and stops reading as feedback. Juice must return to rest.
- **Over-juicing routine actions** (full shake + hit-stop on every footstep) causes nausea and
  hides real impacts. Scale to importance; add a "reduce screen shake"/"reduce flashing"
  accessibility option.
- **Feedback that blocks input** (long freeze, un-cancelable animation) hurts responsiveness.
  Keep juice short and let input buffer through it.

## References

- For the trauma-shake math, easing-curve cheat sheet (which ease for pop vs settle), knockback
  + flash + number-pop recipes, importance-tier presets, and per-engine tween/particle bindings,
  read `references/feedback-recipes.md`.

## Related skills

- `phaser-core` — the play check that measures the feel of a Phaser game.
- `camera-systems` — owns camera follow/deadzone/orbit; this skill only feeds it shake trauma.
- `godot-animation`, `unity-animation` — concrete tween/AnimationPlayer/particle APIs juice rides on.
- `audio-design` — the sound layer of every feedback bundle; ducking and SFX variation.
- `physics-tuning` — knockback forces and the timestep juice must not destabilize.
- `platformer`, `fps-shooter`, `roguelike` — genres whose moment-to-moment feel this elevates.
