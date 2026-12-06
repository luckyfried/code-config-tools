// A jetpack cave game for the play check's tests. Each fixture page sets window.JETPACK to tune it.
const CFG = Object.assign(
  {
    gravity: 500, // px/s² pulling the pilot down
    impulse: 260, // upward speed a press of Space or the up arrow sets
    thrust: 700, // upward pull while Space or the up arrow is held
    startKeys: ["Enter", "Space", "click"],
    startLabel: "Press Enter to fly",
    fit: true, // scale the canvas to the window
    hudX: 16,
    hudOriginX: 0,
    feedback: true, // pops, bursts, and shake
    resetInInit: true,
    gameOverScreen: true, // false restarts the instant the pilot crashes
  },
  window.JETPACK || {},
);

class Title extends Phaser.Scene {
  constructor() {
    super("title");
  }
  create() {
    this.add.text(400, 220, "JETPACK CAVE", { fontSize: "56px", color: "#ffd166" }).setOrigin(0.5);
    this.add.text(400, 320, CFG.startLabel, { fontSize: "28px", color: "#ffffff" }).setOrigin(0.5);
    const go = () => this.scene.start("play");
    this.input.keyboard.on("keydown", (e) => {
      if (CFG.startKeys.includes(e.code)) go();
    });
    if (CFG.startKeys.includes("click")) this.input.on("pointerdown", go);
  }
}

class Play extends Phaser.Scene {
  constructor() {
    super("play");
    if (!CFG.resetInInit) this.gold = 0;
  }
  init() {
    if (CFG.resetInInit) this.gold = 0;
    this.over = false;
  }
  create() {
    this.add.rectangle(400, 590, 800, 20, 0x6b4f3a);
    this.add.rectangle(400, 10, 800, 20, 0x6b4f3a);
    this.player = this.add.rectangle(200, 300, 28, 28, 0xffcc33);
    this.physics.add.existing(this.player);
    this.player.body.setCollideWorldBounds(true);
    this.coins = this.physics.add.group({ allowGravity: false });
    for (const x of [330, 470, 610]) for (const y of [270, 330]) this.spawnCoin(x, y);
    this.time.addEvent({ delay: 650, loop: true, callback: () => this.spawnCoin(820, Phaser.Math.Clamp(this.player.y, 60, 520)) });
    this.physics.add.overlap(this.player, this.coins, (p, coin) => this.collect(coin));
    this.goldText = this.add.text(CFG.hudX, 16, "GOLD 0", { fontSize: "28px", color: "#ffd166" }).setOrigin(CFG.hudOriginX, 0);
    this.keys = this.input.keyboard.addKeys("SPACE,UP,LEFT,RIGHT,ENTER,R");
    this.input.keyboard.on("keydown", (e) => this.press(e.code));
    this.input.keyboard.on("keyup", (e) => {
      if (!this.over && (e.code === "ArrowLeft" || e.code === "ArrowRight")) this.player.body.setVelocityX(0);
    });
    this.input.on("pointerdown", () => this.press("click"));
  }
  spawnCoin(x, y) {
    const coin = this.add.circle(x, y, 18, 0xffd166);
    this.coins.add(coin);
    coin.body.setVelocityX(-220);
  }
  press(code) {
    if (this.over) {
      if (["Enter", "Space", "KeyR", "click"].includes(code)) this.scene.restart();
      return;
    }
    const body = this.player.body;
    if (code === "Space" || code === "ArrowUp" || code === "click") {
      if (CFG.impulse) body.setVelocityY(-CFG.impulse);
      if (CFG.feedback) this.tweens.add({ targets: this.player, scaleY: 1.3, scaleX: 0.8, duration: 70, yoyo: true });
    }
    if (code === "ArrowRight") body.setVelocityX(40);
    if (code === "ArrowLeft") body.setVelocityX(-40);
  }
  collect(coin) {
    coin.destroy();
    this.gold += 1;
    this.goldText.setText(`GOLD ${this.gold}`);
    if (!CFG.feedback) return;
    const pop = this.add.text(this.player.x, this.player.y - 30, "+1", { fontSize: "22px", color: "#ffd166" }).setOrigin(0.5);
    this.tweens.add({ targets: pop, y: pop.y - 40, alpha: 0, duration: 500, onComplete: () => pop.destroy() });
    this.tweens.add({ targets: this.goldText, scale: 1.25, duration: 80, yoyo: true });
  }
  crash() {
    if (this.over) return;
    if (!CFG.gameOverScreen) {
      this.scene.restart();
      return;
    }
    this.over = true;
    this.physics.pause();
    this.player.setFillStyle(0xff4444);
    if (CFG.feedback) this.cameras.main.shake(250, 0.012);
    this.add.text(400, 250, "CRASHED", { fontSize: "56px", color: "#ff6b6b" }).setOrigin(0.5);
    this.add.text(400, 320, `GOLD ${this.gold} - press Enter to fly again`, { fontSize: "24px", color: "#ffffff" }).setOrigin(0.5);
  }
  update() {
    if (this.over) return;
    const held = this.keys.SPACE.isDown || this.keys.UP.isDown;
    this.player.body.setAccelerationY(held ? -CFG.thrust : 0);
    if (this.player.y > 560) this.crash();
    for (const coin of this.coins.getChildren()) if (coin.x < -30) coin.destroy();
  }
}

window.game = new Phaser.Game({
  type: Phaser.AUTO,
  width: 800,
  height: 600,
  backgroundColor: "#1b1b2f",
  physics: { default: "arcade", arcade: { gravity: { y: CFG.gravity } } },
  scale: CFG.fit ? { mode: Phaser.Scale.FIT, autoCenter: Phaser.Scale.CENTER_BOTH } : undefined,
  scene: [Title, Play],
});
