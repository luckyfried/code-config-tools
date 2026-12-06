---
name: phaser-arcade-physics
description: >
  Use Phaser 4 Arcade Physics: give sprites bodies, set velocity and gravity,
  resolve colliders, overlaps, and world bounds, and fit a level's gaps and
  ledges to the player's real jump. Use when a Phaser game needs movement or
  collisions — when the user mentions Arcade Physics, this.physics, setVelocity,
  collider, overlap, gravity, onFloor, or a platformer/top-down controller — or
  when levels, a tile map, or level sketches have to fit how the player jumps.
  For game config, scenes, and the loader use phaser-core. Tunes the first
  seconds so a player pressing keys from the start survives them.
---

Adapted from gamedev-skills/awesome-gamedev-agent-skills (Apache-2.0); see LICENSE and NOTICE.

# Phaser 4 Arcade Physics

Add movement and collision to a Phaser game with the lightweight **Arcade
Physics** engine (AABB rectangles and circles only). Targets **Phaser 4.2** for
new projects; inspect the installed major before editing an existing project.

## When to use

- Use for top-down or platformer movement, velocity/acceleration/gravity, bouncing,
  world bounds, and collision/overlap resolution between sprites, groups, and tiles.
- Use when the scene enables `physics: { default: 'arcade' }` and code calls
  `this.physics.add.*`, `body.setVelocity`, or `this.physics.add.collider`.

**When *not* to use:** the `Game` config, scene structure, asset loading, or
cameras → use `phaser-core`. Hinges, springs, complex polygons, or stacking
rigid bodies → use Matter physics (a different engine; Arcade and Matter bodies
do not interact). For engine-agnostic feel tuning see `physics-tuning`.

## Core workflow

1. **Enable the world.** Set `physics: { default: 'arcade', arcade: { gravity:
   {...}, debug: true } }` in the game or scene config. Turn `debug` on while
   building to see body outlines and velocity vectors.
2. **Give a sprite a body.** Create it with `this.physics.add.sprite(...)` (dynamic)
   or `this.physics.add.staticImage(...)` (static), or attach to an existing object
   with `this.physics.add.existing(obj)`.
3. **Drive it through the body, not by setting `x`/`y`.** Use `setVelocity`,
   `setAcceleration`, gravity, `setBounce`, and `setCollideWorldBounds`. The engine
   integrates position from velocity each step (already frame-rate independent).
4. **Resolve interactions.** `this.physics.add.collider(a, b)` separates bodies;
   `this.physics.add.overlap(a, b, cb)` detects without separating (pickups,
   triggers). Pass a callback to react.
5. **Group many objects.** Use `this.physics.add.group()` (dynamic) or
   `staticGroup()` (platforms) so one collider call handles all members.
6. **Check ground contact** with `body.onFloor()` / `body.blocked.down` before
   jumping. Run with `debug: true` and confirm bodies, contacts, and bounds.
7. **Tune the first seconds** so a player who presses keys from the start is still
   alive 5 s later (see "The first seconds" below). When the work is a level (a tile
   map, a levels file, the person's sketches), size every gap and ledge to the jump
   first (see "Levels that fit the jump" below).
8. **Play it with phaser-core's play check before you report**, fix what it names, and
   run it again until it passes; never report the play as untested. With `S` meaning
   this skill's folder (the directory holding this SKILL.md):

   ```sh
   node S/../phaser-core/scripts/play-check.mjs index.html
   ```

   Its lines, its options, and the fix loop are in phaser-core's SKILL.md, "The play
   check". A game that throws on load is not done.

## The first seconds

A first-time player, and the recorded film, start pressing from the first second: the
check taps Space or the up arrow every 0.47 s (each press held 0.12 s) while holding the
right arrow, starting 0.35 s after the start key. Gravity, the control's push, and the
first gap decide whether that player survives. Do the arithmetic before you pick numbers:

- **A fall from rest** covers `d = ½·g·t²`. A player who has not pressed yet should take
  at least 1 s to reach anything deadly, so `g ≤ 2·h` for a start `h` px above it. With
  the floor 260 px below the start, `g` is 520 or less.
- **A press must outweigh the fall between presses.** A press that sets the upward speed
  to `v` holds the height with a press every `T` seconds when `v ≥ g·T/2`. With `g = 500`
  and `T = 0.47 s`, `v` is at least 118; pick about twice that so a late press still
  climbs.
- **A thrust only while held** adds `(thrust − g)·0.12` px/s of lift per tap and loses
  `g·0.35` px/s in each gap; when the loss is bigger, the pilot sinks faster each cycle
  however fast the player taps. Give a press an impulse (`setVelocityY(-v)` on key down),
  and keep the hold for steering.
- **The ceiling blocks; it never kills.** A good tapper climbs, and
  `setCollideWorldBounds(true)` stops the body at the top.
- **The first obstacle or gap is 3 s or more away**: at least `speed × 3` px ahead of the
  spawn (660 px at a 220 px/s scroll or run speed). **The first pickups sit on the path**
  the player takes in the first 2 s, at the start height, so one is collected right away.
- **Or let the start wait for the player**: keep gravity at 0 until the first key, then
  switch it on (`this.physics.world.gravity.y = 500`).

Worked example, a jetpack cave with the floor 260 px below the start:

| Tuning | What the pressing player gets |
|---|---|
| `gravity.y = 900`, thrust 1400 px/s² only while Space is held | Each 0.12 s tap adds 60 px/s of lift; each 0.35 s gap adds 315 px/s of fall. The pilot hits the floor 0.8 to 0.9 s after the start, inside the first second. |
| `gravity.y = 500`, a press sets `velocityY = -260`, thrust 700 px/s² while held, solid ceiling | Each press climbs 67 px over the next 0.47 s; a 0.87 s pause still ends 37 px higher. With no presses at all the pilot takes 1.0 s to fall the 260 px. The play check passes. |

```js
// Tuned first seconds for a hold-and-tap flyer.
const config = { physics: { default: 'arcade', arcade: { gravity: { y: 500 } } } };

create() {
  this.player = this.physics.add.sprite(200, 300, 'pilot').setCollideWorldBounds(true);
  this.input.keyboard.on('keydown-SPACE', () => this.player.setVelocityY(-260));
  this.input.keyboard.on('keydown-UP', () => this.player.setVelocityY(-260));
  this.keys = this.input.keyboard.addKeys('SPACE,UP');
}

update() {
  const held = this.keys.SPACE.isDown || this.keys.UP.isDown;
  this.player.setAccelerationY(held ? -700 : 0);
}
```

A platformer has the same rule: a player holding the right arrow and tapping jump must
not walk into a pit or an enemy in the first 3 s. Put the first gap at least `run speed ×
3` px from the spawn, and make the first hazard visible before it can be reached.

## Levels that fit the jump

A level drawn by hand, or a sketch the person hands you, rarely fits the player's real
jump. Before you place a tile, work out the reach from the numbers the game uses (run
speed `s`, jump speed `v`, gravity `g`, the body's width `w`), and when the person asks to
keep how the player moves, change the level, never the movement:

- **Height.** A jump peaks `v²/(2·g)` px above where it left the ground. A ledge higher
  than that is a wall; give every step the player must climb some room under the peak.
- **Width.** The body stands while any part of it is over the edge, so a running jump
  crosses at most `s·2·v/g + w` px from ledge to ledge. Size a gap the player must cross
  at 70% of that, and keep the full reach for an optional reward. A run of spikes in the
  floor is a gap of the same width; spikes standing on top of the floor allow less, since
  the body has to clear their top as well.
- **The path.** Every gap has to be crossable from the ground the player is running on
  when they reach it. A pit wider than the reach that can be crossed only from the far
  end of one raised ledge is a fall for a player who holds right and taps jump, and the
  film and the play check both play that way. Narrow the pit to the reach (ground in from
  one side, or a ledge inside it) and keep the shape the person drew.
- **The start.** The first gap or hazard is at least `s × 3` px from the spawn (see "The
  first seconds"). When a sketch draws one nearer, add flat ground before it, so every
  shape the person drew stays as drawn.
- **The proof.** A search that finds a route to the goal proves the goal can be reached;
  it does not prove the start is easy or that a player holding right gets past each gap.
  Run the play check of step 8 (`node S/../phaser-core/scripts/play-check.mjs index.html`,
  with `--player <field>` when the player is not `this.player`) and change the level until
  the player is still alive 5 s after the start.

Worked example, a platformer with `s = 200`, `v = 450`, `g = 1200`, a 28 px body, and 32 px
tiles:

| The number | The arithmetic | In tiles |
|---|---|---|
| Peak height | `450² / (2·1200)` = 84 px | a 2-tile step (64 px) is fine; a 3-tile one (96 px) is a wall |
| Widest gap | `200 · 2·450/1200 + 28` = 178 px | 5.6 tiles with a perfect jump; a required gap 125 px, so 3 tiles |
| First gap or hazard | `200 · 3` = 600 px | 19 tiles of ground from the spawn |

## Patterns

### 1. Enable Arcade Physics (game config)

```js
const config = {
  type: Phaser.AUTO,
  width: 800, height: 600,
  physics: {
    default: 'arcade',
    arcade: {
      gravity: { x: 0, y: 600 },  // top-down? use { x: 0, y: 0 }
      debug: false                // true to draw bodies + velocity while building
    }
  },
  scene: [PlayScene]
};
new Phaser.Game(config);
```

### 2. Top-down movement (velocity from input)

```js
create() {
  this.player = this.physics.add.sprite(400, 300, 'player');
  this.player.setCollideWorldBounds(true);
  this.cursors = this.input.keyboard.createCursorKeys();
}

update() {
  const speed = 220;
  const body = this.player.body;
  body.setVelocity(0);                              // reset each frame
  if (this.cursors.left.isDown)  body.setVelocityX(-speed);
  if (this.cursors.right.isDown) body.setVelocityX(speed);
  if (this.cursors.up.isDown)    body.setVelocityY(-speed);
  if (this.cursors.down.isDown)  body.setVelocityY(speed);
  body.velocity.normalize().scale(speed);           // keep diagonals same speed
}
```

### 3. Platformer jump (gravity + ground check)

```js
create() {
  this.player = this.physics.add.sprite(100, 450, 'player');
  this.player.setCollideWorldBounds(true);

  // Static platforms: one body each, never moved by collisions.
  this.platforms = this.physics.add.staticGroup();
  this.platforms.create(400, 568, 'ground');
  this.physics.add.collider(this.player, this.platforms);

  this.cursors = this.input.keyboard.createCursorKeys();
}

update() {
  const onGround = this.player.body.blocked.down; // or this.player.body.onFloor()
  if (this.cursors.left.isDown)  this.player.setVelocityX(-160);
  else if (this.cursors.right.isDown) this.player.setVelocityX(160);
  else this.player.setVelocityX(0);

  if (this.cursors.up.isDown && onGround) this.player.setVelocityY(-450);
}
```

### 4. Colliders vs overlaps (separate vs detect)

```js
// Push apart and react: player vs enemies.
this.physics.add.collider(this.player, this.enemies, (player, enemy) => {
  this.handleHit(player, enemy);
});

// Detect without pushing: collect coins. The 4th arg is an optional
// process callback returning a boolean to filter pairs before the main callback.
this.physics.add.overlap(this.player, this.coins, (player, coin) => {
  coin.disableBody(true, true);              // deactivate + hide
  this.registry.inc('score', 10);
});
```

### 5. A group of moving objects

```js
this.bullets = this.physics.add.group({
  defaultKey: 'bullet',
  maxSize: 30                  // pool size; reuse instead of allocating
});

fire(x, y) {
  const bullet = this.bullets.get(x, y);     // reuses an inactive bullet if available
  if (!bullet) return;                       // pool is full: every bullet is active
  bullet.enableBody(true, x, y, true, true);
  bullet.setVelocityY(-500);
}

update() {
  // Return off-screen bullets to the pool, or firing stops after 30 shots.
  this.bullets.getChildren().forEach((bullet) => {
    if (bullet.active && bullet.y < -32) bullet.disableBody(true, true);
  });
}
```

## Pitfalls

- **Sprite ignores physics** → it was added with `this.add.sprite` instead of
  `this.physics.add.sprite` (or `this.physics.add.existing(obj)`), so it has no body.
- **Setting `sprite.x` directly fights the engine** → move dynamic bodies with
  `setVelocity`/`setAcceleration`. Direct position writes can tunnel through colliders.
- **Diagonal movement is faster** → independent X and Y velocities add up; normalise
  the velocity vector and rescale to the intended speed.
- **Platforms get pushed by the player** → use a `staticGroup`, or set
  `body.setImmovable(true)` on a dynamic platform.
- **`onFloor()` is always false** → the body needs something to collide with; add the
  `collider` against the ground/platforms before checking, and ensure gravity is on.
  Standing on an ordinary dynamic body does not count as blocked; make platforms
  static, immovable, or non-pushable (`platform.setPushable(false)`).
- **Moved a static body but collisions are stale** → static bodies don't auto-sync;
  call `body.updateFromGameObject()` (or `refreshBody()` on the game object).
- **Collider added every frame** → register `collider`/`overlap` once in `create`,
  not in `update`.
- **Fast bullets pass through thin walls** → Arcade has no swept collision; a body
  that moves farther than a wall's thickness in one physics step skips it. Thicken
  the wall's body, cap speed with `setMaxVelocity`, or raise the step rate
  (`arcade: { fps: 120 }`, default 60) at extra CPU cost.
- **Bodies pass through each other after adding collision categories** → a pair only
  collides when each side's mask includes the other's category, and untouched bodies
  keep mask `1`. Widen the other side's mask too, and set groups and their members
  separately (see the reference).
- **Drag does nothing while a key is held** → Arcade applies drag only on an axis
  with zero acceleration; set the acceleration to 0 when input stops.

## References

- For body anatomy and tuning (drag, bounce, max velocity, custom `setSize`/
  `setCircle`/`setOffset` hitboxes, collision categories/masks, and `worldbounds`
  events), read `references/bodies-and-collision.md`.

## Related skills

- `phaser-core` — game config, scenes, loader, cameras (the prerequisite setup), and
  the play check every game passes before it is reported.
- `physics-tuning` — engine-agnostic feel (fixed timestep, tunneling, jitter).
- `platformer` / `tower-defense` — genres that compose this skill.
- `level-design` — laying out tile/platform geometry these bodies collide with.
