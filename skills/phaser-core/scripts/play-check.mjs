#!/usr/bin/env node
/**
 * The play check: plays a Phaser game in a headless browser the way a first-time player does, then says in plain
 * words what failed. A game is not done while a line says FAIL. What each line means and how to fix it:
 * ../references/play-check.md.
 *
 *   node play-check.mjs <index.html | game folder | http(s) URL> [options]
 *
 * Exit 0 when every check passes, 1 when one fails, 2 when the check cannot run.
 */
import { execFileSync } from "node:child_process";
import { existsSync, mkdirSync, mkdtempSync, readFileSync, statSync } from "node:fs";
import { createServer } from "node:http";
import { createRequire } from "node:module";
import { homedir, tmpdir } from "node:os";
import { basename, dirname, extname, join, resolve, sep } from "node:path";
import { pathToFileURL } from "node:url";

const USAGE = `usage: node play-check.mjs <index.html | game folder | http(s) URL> [options]

  --start KEY        the key that starts the game from its title (default Enter); a click on the canvas comes first
  --hold KEY         the key held through the first second of each round of the play (default ArrowRight)
  --player NAME      the play scene's field that holds the player (default player)
  --seconds N        how long after the start the player must still be alive (default 5)
  --no-pickups       the game has nothing to collect
  --file             open the page from disk, as a double click does, instead of serving its folder
  --shots DIR        where the screenshots go (default: a new folder in the system temp folder)
  --playwright PATH  the playwright package folder, when node cannot find it`;

/** The film's window and the phone a page is also looked at on. */
const DESKTOP = { viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1 };
const PHONE = { viewport: { width: 390, height: 844 }, deviceScaleFactor: 3, isMobile: true, hasTouch: true };
/** On Linux, WebGL draws on the graphics card through ANGLE's EGL backend; without these it draws in software. */
const GPU_ARGS = process.platform === "linux" ? ["--use-angle=gl-egl", "--ignore-gpu-blocklist"] : [];
const RUNNING = 5;
const STATUS_WORDS = { 6: "paused", 7: "went to sleep", 8: "shut down", 9: "was destroyed" };
const TAP_MS = 120;
const RESTART_KEYS = ["Enter", "Space", "KeyR", "click"];

class Usage extends Error {}

export function parseArgs(argv) {
  const opts = { start: "Enter", hold: "ArrowRight", player: "player", seconds: 5, pickups: true, file: false, shots: null, playwright: null, target: null };
  const value = (i, name) => {
    if (i + 1 >= argv.length) throw new Usage(`${name} needs a value`);
    return argv[i + 1];
  };
  for (let i = 0; i < argv.length; i += 1) {
    const a = argv[i];
    if (a === "--help" || a === "-h") throw new Usage("");
    else if (a === "--start") opts.start = value(i++, a);
    else if (a === "--hold") opts.hold = value(i++, a);
    else if (a === "--player") opts.player = value(i++, a);
    else if (a === "--seconds") {
      opts.seconds = Number(value(i++, a));
      if (!(opts.seconds > 0)) throw new Usage("--seconds takes a number above 0");
    } else if (a === "--no-pickups") opts.pickups = false;
    else if (a === "--file") opts.file = true;
    else if (a === "--shots") opts.shots = value(i++, a);
    else if (a === "--playwright") opts.playwright = value(i++, a);
    else if (a.startsWith("--")) throw new Usage(`unknown option ${a}`);
    else if (opts.target === null) opts.target = a;
    else throw new Usage(`one page at a time; got ${opts.target} and ${a}`);
  }
  if (opts.target === null) throw new Usage("name the game's index.html, its folder, or its URL");
  return opts;
}

/** Playwright's chromium from --playwright, the current folder, NODE_PATH, or the global npm folder. */
async function loadChromium(flag) {
  const candidates = [];
  if (flag) {
    const p = resolve(flag);
    candidates.push(existsSync(join(p, "index.mjs")) ? join(p, "index.mjs") : existsSync(join(p, "index.js")) ? join(p, "index.js") : p);
  }
  for (const from of [join(process.cwd(), "noop.js"), import.meta.url]) {
    for (const name of ["playwright", "@playwright/test", "playwright-core"]) {
      try {
        candidates.push(createRequire(from).resolve(name));
      } catch {
        // Not reachable from here.
      }
    }
  }
  try {
    const root = execFileSync("npm", ["root", "-g"], { encoding: "utf8", stdio: ["ignore", "pipe", "ignore"] }).trim();
    for (const name of ["playwright", "playwright-core"]) if (existsSync(join(root, name))) candidates.push(join(root, name, "index.js"));
  } catch {
    // No npm on this machine.
  }
  for (const file of candidates) {
    try {
      const mod = await import(pathToFileURL(file).href);
      const chromium = mod.chromium ?? mod.default?.chromium;
      if (chromium) return chromium;
    } catch {
      // Try the next one.
    }
  }
  return null;
}

const TYPES = {
  ".html": "text/html", ".js": "text/javascript", ".mjs": "text/javascript", ".css": "text/css", ".json": "application/json",
  ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".gif": "image/gif", ".svg": "image/svg+xml", ".webp": "image/webp",
  ".wav": "audio/wav", ".mp3": "audio/mpeg", ".ogg": "audio/ogg", ".m4a": "audio/mp4", ".woff2": "font/woff2", ".woff": "font/woff",
  ".ttf": "font/ttf", ".txt": "text/plain", ".xml": "application/xml", ".tmj": "application/json", ".tmx": "application/xml", ".wasm": "application/wasm",
};

/** A static server for `root` on 127.0.0.1 and the port the kernel picks. */
function serve(root) {
  const server = createServer((req, res) => {
    let file = resolve(root, `.${decodeURIComponent(new URL(req.url, "http://page").pathname)}`);
    if (file !== root && !file.startsWith(root + sep)) return res.writeHead(403).end();
    if (existsSync(file) && statSync(file).isDirectory()) file = join(file, "index.html");
    if (!existsSync(file)) return res.writeHead(404).end();
    res.writeHead(200, { "content-type": TYPES[extname(file).toLowerCase()] ?? "application/octet-stream" });
    return res.end(readFileSync(file));
  });
  return new Promise((done) => server.listen(0, "127.0.0.1", () => done({ url: `http://127.0.0.1:${server.address().port}/`, close: () => server.close() })));
}

/**
 * Runs in the page before its scripts. Finds the Phaser game (a game made from a Phaser loaded by a script tag is
 * found as it boots; a bundled one through window.game), and records after every rendered frame what the check
 * reads: the play scene (the scene whose `playerName` field holds an object, a running one first), the player, the
 * run's counters, tweens, live particles, camera effects, and visible texts, plus every key and click with its time.
 */
function probe(playerName) {
  if (window.__playCheck) return;
  const RUNNING = 5;
  const pc = { frames: [], keys: [], texts: [], game: null, error: null };
  window.__playCheck = pc;
  const set = (s) => new Set(s.split(" "));
  const PICKUP = set("coin coins gold gem gems jewel jewels star stars candy candies collected pickup pickups loot scrap fruit fruits orb orbs crystal crystals treasure treasures nugget nuggets diamond diamonds token tokens berry berries cherry cherries apple apples bone bones carrot carrots egg eggs fly flies ring rings food shard shards");
  const SCORE = set("score points");
  const LIVES = set("lives life heart hearts hp health");
  const EXTRA = set("player left remaining count num n total got collected picked held carried current cur run group pool");
  const ENDED = set("gameover isgameover over isover dead isdead crashed hascrashed ended gameended lost died playerdead dying");
  const words = (name) => name.replace(/([a-z0-9])([A-Z])/g, "$1 $2").toLowerCase().split(/[^a-z0-9]+/).filter(Boolean);
  const kindOf = (name) => {
    const w = words(name);
    if (!w.length || !w.every((x) => LIVES.has(x) || PICKUP.has(x) || SCORE.has(x) || EXTRA.has(x))) return null;
    if (w.some((x) => LIVES.has(x))) return "lives";
    if (w.some((x) => PICKUP.has(x))) return "pickup";
    if (w.some((x) => SCORE.has(x))) return "score";
    return null;
  };
  const ids = new WeakMap();
  let nextId = 1;
  const idOf = (o) => {
    if (!ids.has(o)) ids.set(o, nextId++);
    return ids.get(o);
  };
  const status = (s) => s.sys.settings.status;
  const walk = (list, out) => {
    for (const o of list || []) {
      out.push(o);
      if (Array.isArray(o.list)) walk(o.list, out);
    }
    return out;
  };
  const objects = (s) => walk(s.sys.displayList ? s.sys.displayList.list : [], []);
  const isText = (o) => o.type === "Text" || o.type === "BitmapText";
  const shown = (o) => {
    for (let p = o; p; p = p.parentContainer) if (!p.visible || p.alpha < 0.05) return false;
    return true;
  };
  const playScene = (game) => {
    let best = null;
    for (const s of game.scene.scenes) {
      const p = s[playerName];
      if (!p || typeof p !== "object") continue;
      if (!best || (status(s) === RUNNING && status(best) !== RUNNING)) best = s;
    }
    return best;
  };
  const counters = (s, game) => {
    const out = {};
    const take = (label, name, v) => {
      if (typeof v === "number" && Number.isFinite(v)) {
        const k = kindOf(name);
        if (k) out[label + name] = [k, v];
      } else if (v && typeof v === "object" && v.children && typeof v.countActive === "function" && kindOf(name) === "pickup") {
        try {
          out[label + name] = ["group", v.countActive(true)];
        } catch {
          // A group its scene destroyed.
        }
      }
    };
    for (const name of Object.keys(s)) take("", name, s[name]);
    const reg = game.registry && game.registry.list;
    if (reg) for (const name of Object.keys(reg)) take("registry ", name, reg[name]);
    const data = s.data && s.data.list;
    if (data) for (const name of Object.keys(data)) take("data ", name, data[name]);
    return out;
  };
  const flagged = (o) => {
    if (!o) return false;
    for (const name of Object.keys(o)) {
      const v = o[name];
      const n = name.toLowerCase().replace(/[^a-z]/g, "");
      if (v === true && ENDED.has(n)) return true;
      if (v === false && (n === "alive" || n === "isalive")) return true;
    }
    return false;
  };
  const cameraEffect = (s) => {
    const c = s.cameras && s.cameras.main;
    return !!c && ["shakeEffect", "flashEffect", "fadeEffect", "zoomEffect", "rotateToEffect"].some((k) => c[k] && c[k].isRunning);
  };
  pc.textsNow = () => {
    const game = pc.game;
    const out = { t: performance.now(), W: game.scale.width, H: game.scale.height, items: [] };
    for (const s of game.scene.scenes) {
      if ((status(s) !== RUNNING && status(s) !== 6) || s.sys.settings.visible === false) continue;
      const cam = s.cameras && s.cameras.main;
      if (!cam) continue;
      const ox = cam.width * cam.originX;
      const oy = cam.height * cam.originY;
      for (const o of objects(s)) {
        if (!isText(o) || !shown(o) || !String(o.text).trim()) continue;
        const b = o.getBounds();
        const sx = (x) => cam.x + ox + cam.zoom * (x - cam.scrollX * (o.scrollFactorX ?? 1) - ox);
        const sy = (y) => cam.y + oy + cam.zoom * (y - cam.scrollY * (o.scrollFactorY ?? 1) - oy);
        out.items.push({ s: s.sys.settings.key, text: String(o.text).replace(/\s+/g, " ").trim().slice(0, 60), l: sx(b.x), r: sx(b.right), t: sy(b.y), b: sy(b.bottom) });
      }
    }
    return out;
  };
  let lastTexts = 0;
  const sample = () => {
    const game = pc.game;
    const running = game.scene.scenes.filter((x) => status(x) === RUNNING);
    let tw = 0;
    let pa = 0;
    let tx = 0;
    let fx = false;
    for (const r of running) {
      const t = r.tweens;
      if (t) tw += typeof t.getTweens === "function" ? t.getTweens().length : (t.tweens || t._active || []).length;
      for (const o of objects(r)) {
        if (typeof o.getAliveParticleCount === "function") pa += o.getAliveParticleCount();
        if (isText(o) && shown(o)) tx += 1;
      }
      fx = fx || cameraEffect(r);
    }
    const f = { t: performance.now(), run: running.map((r) => r.sys.settings.key).join(", "), tw, pa, tx, fx };
    const s = playScene(game);
    if (s) {
      const p = s[playerName];
      const b = p.body;
      Object.assign(f, { key: s.sys.settings.key, st: status(s), pid: idOf(p), live: !!(p.active && p.scene), x: p.x, y: p.y });
      if (b && b.velocity) Object.assign(f, { vx: b.velocity.x, vy: b.velocity.y, on: b.enable !== false });
      f.look = [p.scaleX, p.scaleY, p.angle, p.alpha, p.tintTopLeft ?? p.tint].map(String).join("|");
      f.pose = String(p.frame && p.frame.name);
      f.paused = !!(s.physics && s.physics.world && s.physics.world.isPaused);
      f.flag = flagged(s) || flagged(p);
      f.c = counters(s, game);
    }
    pc.frames.push(f);
    if (f.t - lastTexts >= 250) {
      lastTexts = f.t;
      pc.texts.push(pc.textsNow());
    }
  };
  pc.attach = (game) => {
    if (pc.game || !game || !game.events || !game.scene) return;
    pc.game = game;
    game.events.on("postrender", () => {
      try {
        sample();
      } catch (e) {
        pc.error = pc.error || String(e && e.stack ? e.stack : e);
      }
    });
  };
  const isGame = (g) => !!(g && typeof g === "object" && g.scene && Array.isArray(g.scene.scenes) && g.events && g.loop);
  pc.find = () => {
    if (pc.game) return true;
    let g = null;
    try {
      g = window.game;
    } catch {}
    if (!isGame(g)) {
      try {
        g = (0, eval)("typeof game !== 'undefined' ? game : null");
      } catch {}
    }
    if (!isGame(g)) {
      for (const k of Object.keys(window)) {
        try {
          if (isGame(window[k])) {
            g = window[k];
            break;
          }
        } catch {}
      }
    }
    if (isGame(g)) pc.attach(g);
    return !!pc.game;
  };
  pc.endRun = () => {
    const s = pc.game && playScene(pc.game);
    if (!s) return null;
    for (const m of ["gameOver", "endGame", "die", "lose", "crash", "killPlayer", "playerDied", "onDeath", "handleDeath", "loseLife", "loseBall", "playerHit", "hurt", "takeDamage"]) {
      if (typeof s[m] !== "function") continue;
      try {
        s[m](s[playerName]);
        return { name: m };
      } catch (e) {
        return { name: m, error: String(e && e.message) };
      }
    }
    return null;
  };
  pc.geometry = () => {
    const c = pc.game.canvas.getBoundingClientRect();
    return { l: c.left, t: c.top, w: c.width, h: c.height, vw: innerWidth, vh: innerHeight, W: pc.game.scale.width, H: pc.game.scale.height };
  };
  let P;
  const patch = (ns) => {
    try {
      const proto = ns && ns.Game && ns.Game.prototype;
      if (proto && typeof proto.boot === "function" && !proto.__playCheck) {
        const boot = proto.boot;
        proto.boot = function (...a) {
          pc.attach(this);
          return boot.apply(this, a);
        };
        proto.__playCheck = true;
      }
    } catch {}
    return ns;
  };
  try {
    Object.defineProperty(window, "Phaser", { configurable: true, enumerable: true, get: () => P, set: (v) => { P = patch(v); } });
  } catch {}
  const key = (down) => (e) => pc.keys.push({ t: performance.now(), code: e.code || e.key, down, repeat: !!e.repeat });
  addEventListener("keydown", key(true), true);
  addEventListener("keyup", key(false), true);
  addEventListener("pointerdown", () => pc.keys.push({ t: performance.now(), code: "click", down: true, repeat: false }), true);
}

/** One page of the game in its own browser context, with what it recorded so far. */
async function openPage(browser, url, device, playerName, network) {
  const context = await browser.newContext(device);
  const origin = new URL(url).protocol === "file:" ? null : new URL(url).origin;
  await context.route("**/*", (route) => {
    const u = route.request().url();
    if (u.startsWith("data:") || u.startsWith("blob:") || u.startsWith("file:") || (origin && new URL(u).origin === origin)) return route.continue();
    network.push(u);
    return route.abort();
  });
  await context.addInitScript(probe, playerName);
  const page = await context.newPage();
  const errors = [];
  page.on("pageerror", (e) => errors.push(String(e.message || e)));
  page.on("console", (m) => {
    if (m.type() === "error") errors.push(m.text());
  });
  const rec = { frames: [], keys: [], texts: [] };
  const pull = async () => {
    const got = await page.evaluate(() => {
      const pc = window.__playCheck;
      const out = { frames: pc.frames, keys: pc.keys, texts: pc.texts, error: pc.error };
      pc.frames = [];
      pc.keys = [];
      pc.texts = [];
      return out;
    });
    rec.frames.push(...got.frames);
    rec.keys.push(...got.keys);
    rec.texts.push(...got.texts);
    rec.error = got.error;
    return rec;
  };
  const textsNow = async () => {
    const t = await page.evaluate(() => window.__playCheck.textsNow());
    rec.texts.push(t);
    return t;
  };
  try {
    await page.goto(url, { waitUntil: "networkidle", timeout: 15000 });
  } catch (e) {
    errors.push(`the page did not finish loading in 15 s: ${e.message.split("\n")[0]}`);
  }
  let found = false;
  for (let i = 0; i < 25 && !found; i += 1) {
    found = await page.evaluate(() => window.__playCheck.find()).catch(() => false);
    if (!found) await page.waitForTimeout(200);
  }
  return { context, page, errors, rec, pull, textsNow, found };
}

const sleep = (page, ms) => page.waitForTimeout(Math.max(0, ms));
const tap = (page, key) => page.keyboard.press(key, { delay: TAP_MS });

async function clickCanvas(page) {
  const box = await page.$("canvas").then((c) => c && c.boundingBox()).catch(() => null);
  if (box) await page.mouse.click(box.x + box.width / 2, box.y + box.height / 2);
}

/**
 * The play: a click on the canvas and the start key, then three rounds of holding `hold` (the right arrow unless
 * told) while tapping space, the up arrow, and space 0.35 s apart, then the left arrow for 0.4 s. A tap of the held
 * key is left out, so it stays held.
 */
async function playRounds(page, hold) {
  for (let round = 0; round < 3; round += 1) {
    await page.keyboard.down(hold);
    for (const key of ["Space", "ArrowUp", "Space"]) {
      await sleep(page, 350);
      if (key !== hold) await tap(page, key);
    }
    await page.keyboard.up(hold);
    await page.keyboard.down("ArrowLeft");
    await sleep(page, 400);
    await page.keyboard.up("ArrowLeft");
  }
}

const keyName = (code) => (code === "click" ? "a click" : code === "KeyR" ? "R" : code);
const dist = (a, b) => Math.hypot(a.x - b.x, a.y - b.y);
const isEnded = (f, armed) => f.key === undefined || f.st !== RUNNING || !f.live || (armed.on && f.on === false) || (armed.paused && f.paused) || (armed.flag && f.flag);
function whyEnded(f, armed) {
  if (f.key === undefined) return "the play scene is gone";
  const others = f.run ? ` and the running scene is now "${f.run}"` : "";
  if (f.st !== RUNNING) return `the play scene "${f.key}" ${STATUS_WORDS[f.st] ?? "stopped"}${others}`;
  if (!f.live) return "the player was removed";
  if (armed.on && f.on === false) return "the player's body was switched off";
  if (armed.paused && f.paused) return "physics was paused";
  return "the scene marked the run over";
}
const fmt = (ms) => `${(ms / 1000).toFixed(1)} s`;

/**
 * The events of a run from frame `from`: stop (the run ended), live (it runs again), swap (a new player object),
 * hurt (a lives counter fell), warp (the player put back where the run began), pickup (a pickup counter rose, or a
 * pickup group lost a member, with the same player).
 */
export function timeline(frames, from) {
  const out = [];
  if (from < 0 || from >= frames.length) return out;
  const armed = { on: false, paused: false, flag: false };
  const start = frames[from];
  let prev = start;
  let ended = false;
  for (let i = from; i < frames.length; i += 1) {
    const f = frames[i];
    if (f.on === true) armed.on = true;
    if (f.paused === false) armed.paused = true;
    if (f.flag === false) armed.flag = true;
    const e = isEnded(f, armed);
    if (e && !ended) out.push({ kind: "stop", t: f.t, i, why: whyEnded(f, armed) });
    if (!e && ended) out.push({ kind: "live", t: f.t, i });
    ended = e;
    if (f.pid !== undefined && prev.pid !== undefined && f.pid !== prev.pid) out.push({ kind: "swap", t: f.t, i, why: "a new player was made: the run started over" });
    for (const [name, [k, v]] of Object.entries(f.c ?? {})) {
      const was = prev.c?.[name];
      if (!was) continue;
      if (k === "lives" && v < was[1]) out.push({ kind: "hurt", t: f.t, i, why: `${name} went from ${was[1]} to ${v}` });
      if (f.pid !== prev.pid) continue;
      if ((k === "pickup" || k === "score") && v > was[1]) out.push({ kind: "pickup", t: f.t, i, of: k, name, from: was[1], to: v });
      if (k === "group" && v < was[1]) out.push({ kind: "pickup", t: f.t, i, of: k, name, from: was[1], to: v });
    }
    if (!e && f.pid === prev.pid && f.x !== undefined && dist(prev, f) > 120 && dist(f, start) < 30) out.push({ kind: "warp", t: f.t, i, why: "the player was put back where the run began" });
    prev = f;
  }
  return out;
}

const DEATH = new Set(["stop", "swap", "hurt", "warp"]);

/** The pickups that count: named counters when the game has them, else pickup groups, else the score. */
export function pickupEvents(events, frames) {
  const kinds = new Set(frames.flatMap((f) => Object.values(f.c ?? {}).map(([k]) => k)));
  const use = kinds.has("pickup") ? "pickup" : kinds.has("group") ? "group" : kinds.has("score") ? "score" : null;
  return { use, list: events.filter((e) => e.kind === "pickup" && e.of === use) };
}

/** Whether frame i shows feedback the frame before it did not: a new tween, more particles, a camera effect, a new text, or a change to the player's look. */
function feedbackAt(frames, i) {
  const f = frames[i];
  const p = frames[i - 1];
  if (!p) return null;
  if (f.tw > p.tw) return "a tween";
  if (f.pa > p.pa) return "particles";
  if (f.fx && !p.fx) return "a camera effect";
  if (f.tx > p.tx) return "a new text";
  if (f.pid !== undefined && f.pid === p.pid && f.look !== p.look) return "a change to the player's look";
  return null;
}
function feedbackIn(frames, t0, t1) {
  for (let i = 1; i < frames.length; i += 1) {
    if (frames[i].t < t0 || frames[i].t > t1) continue;
    const what = feedbackAt(frames, i);
    if (what) return what;
  }
  return null;
}

/** For each key pressed in [t0, t1]: answered when, within 250 ms, the player's motion leaves its course, its pose or look changes, or feedback starts. */
export function keyAnswers(keys, frames, t0, t1) {
  const byKey = new Map();
  for (const k of keys) {
    if (!k.down || k.repeat || k.code === "click" || k.t < t0 || k.t > t1) continue;
    const before = frames.filter((f) => f.t <= k.t && f.pid !== undefined).slice(-2);
    const row = byKey.get(k.code) ?? { presses: 0, answered: 0, ms: [] };
    byKey.set(k.code, row);
    row.presses += 1;
    if (before.length < 2) continue;
    const [p2, p1] = before;
    const i1 = frames.indexOf(p1);
    for (let i = i1 + 1; i < frames.length && frames[i].t <= k.t + 250; i += 1) {
      const f = frames[i];
      if (f.pid !== p1.pid) break;
      const n = i - i1;
      const off = (a) => (f[a] === undefined || p1[a] === undefined || p2[a] === undefined ? 0 : Math.abs(f[a] - (p1[a] + (p1[a] - p2[a]) * n)));
      // Velocity leaving its course, or the player moved sideways off its course (a game that moves it by x).
      const moved = off("vx") > 25 || off("vy") > 25 || off("x") > 3 || (f.vx === undefined && off("y") > 3);
      if (moved || f.pose !== p1.pose || feedbackAt(frames, i)) {
        row.answered += 1;
        row.ms.push(f.t - k.t);
        break;
      }
    }
  }
  return byKey;
}

const median = (xs) => {
  const s = [...xs].sort((a, b) => a - b);
  return s.length ? s[Math.floor((s.length - 1) / 2)] : null;
};

/** Texts that stay cut by the canvas edge or the window across two samples in a row: [{text, where, px}]. */
export function clippedTexts(samples, geo) {
  const found = new Map();
  const box = { l: Math.max(0, -geo.l / (geo.w / geo.W)), t: Math.max(0, -geo.t / (geo.h / geo.H)) };
  box.r = Math.min(geo.W, (geo.vw - geo.l) / (geo.w / geo.W));
  box.b = Math.min(geo.H, (geo.vh - geo.t) / (geo.h / geo.H));
  const windowCuts = box.l > 0.5 || box.t > 0.5 || box.r < geo.W - 0.5 || box.b < geo.H - 0.5;
  const cut = (it) => {
    if (it.r <= 0 || it.l >= geo.W || it.b <= 0 || it.t >= geo.H) return null;
    const sides = [["left", box.l - it.l], ["right", it.r - box.r], ["top", box.t - it.t], ["bottom", it.b - box.b]].filter(([, px]) => px > 1);
    if (!sides.length) return null;
    const [where, px] = sides.sort((a, b) => b[1] - a[1])[0];
    const edge = windowCuts && px > 0 && (where === "left" ? it.l >= 0 : where === "right" ? it.r <= geo.W : where === "top" ? it.t >= 0 : it.b <= geo.H) ? "the window's" : "the canvas's";
    return { where: `${edge} ${where} edge`, px: Math.round(px) };
  };
  const sorted = [...samples].sort((a, b) => a.t - b.t);
  for (let i = 0; i + 1 < sorted.length; i += 1) {
    for (const it of sorted[i].items) {
      const c = cut(it);
      if (!c) continue;
      const same = sorted[i + 1].items.find((o) => o.text === it.text && Math.abs(o.l - it.l) < 1 && Math.abs(o.t - it.t) < 1);
      const key = it.text.replace(/\d+/g, "#");
      if (same && !found.has(key)) found.set(key, { text: it.text, ...c });
    }
  }
  return { list: [...found.values()], windowCuts };
}

const shotsDir = (flag) => {
  if (flag) {
    mkdirSync(flag, { recursive: true });
    return resolve(flag);
  }
  return mkdtempSync(join(tmpdir(), "play-check-"));
};
/** A path as the reader can use it: relative to the current folder when inside it, else from ~ when inside the home folder. */
const shown = (p) => {
  const here = process.cwd() + sep;
  if (p.startsWith(here)) return p.slice(here.length);
  return p.startsWith(homedir() + sep) ? `~${p.slice(homedir().length)}` : p;
};

/** Waits up to `ms` for `test` to return something, reading the page's record every `every` ms. */
async function waitFor(desk, ms, test, every = 250) {
  const until = Date.now() + ms;
  while (Date.now() < until) {
    await sleep(desk.page, every);
    await desk.pull();
    const got = test();
    if (got) return got;
  }
  return null;
}

/** Plays the game in the desktop window and writes its lines; returns the canvas geometry. */
async function playDesktop(desk, opts, shots, { ok, fail, note }) {
  const { page, rec } = desk;
  await page.screenshot({ path: join(shots, "title.png") });
  await desk.textsNow();
  await sleep(page, 300);
  await desk.textsNow();
  const geo = await page.evaluate(() => window.__playCheck.geometry());
  await sleep(page, 400);
  await clickCanvas(page);
  const nodeStart = Date.now();
  await tap(page, opts.start);
  await desk.pull();
  const t0 = rec.keys.filter((k) => k.down && k.code !== "click").at(-1)?.t ?? rec.frames.at(-1)?.t ?? 0;
  const startedAt = () => rec.frames.findIndex((f) => f.t >= t0 && f.key !== undefined && f.st === RUNNING && f.live);
  await waitFor(desk, 2000, () => startedAt() >= 0, 30);
  const from = startedAt();
  if (from < 0) {
    const was = rec.frames.filter((f) => f.t < t0).at(-1)?.run ?? "";
    const now = rec.frames.at(-1)?.run ?? "";
    if (now === was) fail("lines", `${opts.start} did not start the game: 2 s after a click and the ${opts.start} key the screen is still the scene "${now || "none"}". Start the run on ${opts.start} and on a click, as well as on any other key the title names.`);
    else fail("lines", `after ${opts.start} the running scene is "${now}", but no running scene has a "${opts.player}" field. Keep the player in this.${opts.player}, or pass --player <the field that holds it>.`);
    return geo;
  }
  const base = rec.frames[from];
  ok("lines", `${opts.start} started the game: scene "${base.key}" with its ${opts.player}`);
  const shotAt = async (s) => {
    await sleep(page, nodeStart + s * 1000 - Date.now());
    await page.screenshot({ path: join(shots, `play-${s}s.png`) });
  };
  await Promise.all([playRounds(page, opts.hold), shotAt(1), shotAt(3), shotAt(Math.ceil(opts.seconds))]);
  await sleep(page, nodeStart + opts.seconds * 1000 + 200 - Date.now());
  await desk.pull();
  const deadline = t0 + opts.seconds * 1000;
  const early = timeline(rec.frames, from).find((e) => DEATH.has(e.kind));
  if (early && early.t < deadline) {
    fail("lines", `the player died ${fmt(early.t - t0)} after the start (${early.why}). The play presses keys from the first second the way a new player does, and the player must still be alive ${opts.seconds} s after the start: give the first seconds a safe stretch, gentler gravity, or a start that waits for the first key (phaser-arcade-physics, "The first seconds"). The screenshots show where it happened.`);
  } else ok("lines", `the player was still alive ${opts.seconds} s after the start`);
  if (opts.pickups) {
    const windowEnd = Math.min(deadline, early?.t ?? Infinity);
    const pk = pickupEvents(timeline(rec.frames, from).filter((e) => e.t <= windowEnd), rec.frames);
    if (!pk.use) fail("lines", "found nothing to collect: no counter on the play scene or the registry is named for a pickup (coins, gold, gems, stars, score). Keep the count in a field named for it, or pass --no-pickups if the game has nothing to collect.");
    else if (!pk.list.length) {
      const names = Object.entries(base.c).filter(([, [k]]) => k === pk.use).map(([n, [, v]]) => `${n} ${v}`).join(", ");
      fail("lines", `no pickup was collected in the first ${opts.seconds} s (${names}). The first pickups belong on the path the player takes in the first seconds, so a new player collects one right away.`);
    } else {
      const p0 = pk.list[0];
      ok("lines", `${pk.list.length} pickup${pk.list.length > 1 ? "s" : ""} collected in the first ${opts.seconds} s (the first at ${fmt(p0.t - t0)}: ${p0.name} ${p0.from} to ${p0.to})`);
    }
  }

  // The game over: the run has ended, or ends while the player only taps Space now and then, or ends when the check calls the scene's own end-of-run method.
  const overAfter = (after) => {
    const evs = timeline(rec.frames, from);
    for (const e of evs) {
      if (e.t < after) continue;
      if (e.kind === "stop") return e;
      if (e.kind === "swap" && !evs.some((h) => h.kind === "hurt" && Math.abs(h.t - e.t) < 150)) return e;
    }
    return null;
  };
  const lastChange = [...timeline(rec.frames, from)].reverse().find((e) => e.kind === "stop" || e.kind === "live");
  const idle = async () => {
    // A tap of Space every 2 s and nothing else, until 10 s pass with no life lost (40 s at most).
    const quietFrom = rec.frames.at(-1).t;
    const cap = Date.now() + 40000;
    let until = Date.now() + 10000;
    let hurts = 0;
    let nextTap = Date.now() + 2000;
    while (Date.now() < Math.min(until, cap)) {
      await sleep(page, 250);
      await desk.pull();
      const got = overAfter(quietFrom);
      if (got) return got;
      const n = timeline(rec.frames, from).filter((e) => e.kind === "hurt" && e.t > quietFrom).length;
      if (n > hurts) {
        hurts = n;
        until = Date.now() + 10000;
      }
      if (Date.now() >= nextTap) {
        await tap(page, "Space");
        nextTap = Date.now() + 2000;
      }
    }
    return null;
  };
  let over = lastChange?.kind === "stop" ? lastChange : await idle();
  let called = null;
  if (!over) {
    // The scene's own end-of-run method, or its lose-a-life method until the lives run out.
    const after = rec.frames.at(-1).t;
    for (let calls = 1; calls <= 10 && !over; calls += 1) {
      const call = await page.evaluate(() => window.__playCheck.endRun());
      if (!call) break;
      called = `${call.name}()${calls > 1 ? ` ${calls} times` : ""}`;
      if (call.error) {
        called = `${call.name}(), which threw "${call.error}",`;
        break;
      }
      over = await waitFor(desk, calls === 1 ? 2000 : 600, () => overAfter(after));
    }
  }
  if (!over) {
    const idled = "the run never ended while the player only tapped Space every 2 s";
    fail("lines", called ? `no game over came: ${idled}, and the check's call of the play scene's ${called} did not end it either.` : `no game over came: ${idled}, and the play scene has no gameOver() or loseLife() method for the check to call. Give the scene a gameOver() that ends the run, so the restart can be checked.`);
    return geo;
  }
  const how = called ? ` (the check called ${called})` : "";
  let restart = over.kind === "swap" ? { key: null, e: over } : null;
  if (!restart) {
    await sleep(page, 1000);
    await page.screenshot({ path: join(shots, "game-over.png") });
    await desk.textsNow();
    await sleep(page, 300);
    await desk.textsNow();
    const liveAfter = (t) => timeline(rec.frames, from).find((e) => (e.kind === "live" || e.kind === "swap") && e.t > t);
    for (const key of RESTART_KEYS) {
      await desk.pull();
      const before = rec.frames.at(-1).t;
      const live = liveAfter(over.t);
      if (live) {
        const pressed = rec.keys.filter((k) => k.down && k.t <= live.t && k.t > live.t - 600).at(-1);
        restart = { key: pressed ? keyName(pressed.code) : null, e: live };
        break;
      }
      if (key === "click") await clickCanvas(page);
      else await tap(page, key);
      const e = await waitFor(desk, 2500, () => liveAfter(before));
      if (e) {
        restart = { key: keyName(key), e };
        break;
      }
    }
  }
  if (!restart) fail("lines", `after the game over${how}, none of Enter, Space, R, or a click started a new run. Restart on Enter and on a click, and say so on the game over screen.`);
  else {
    await sleep(page, 300);
    await desk.pull();
    await page.screenshot({ path: join(shots, "restart.png") });
    const fresh = rec.frames.slice(restart.e.i).find((f) => f.key !== undefined && f.live);
    const kept = Object.entries(fresh?.c ?? {}).filter(([n, [k, v]]) => base.c[n] && (k === "lives" ? v < base.c[n][1] : k !== "group" && v > base.c[n][1]));
    const what = restart.key ? `${restart.key} started a new run after the game over${how}` : `the run started over by itself after the game over${how}`;
    if (kept.length) fail("lines", `${what}, but it kept ${kept.map(([n, [, v]]) => `${n} ${v}`).join(", ")} from the last one (the first run began at ${kept.map(([n]) => `${n} ${base.c[n][1]}`).join(", ")}). Reset run state in init(), not in the constructor.`);
    else ok("lines", `${what}, with the counts back where a run begins`);
  }

  // Feel: every key answered, every pickup and the crash seen, and a game over a player can read.
  const events = timeline(rec.frames, from);
  const firstEnd = Math.min(early?.t ?? Infinity, t0 + 4500);
  const rows = [...keyAnswers(rec.keys, rec.frames, t0 + 30, firstEnd).entries()];
  // Each key's quickest answer: a press that lands mid-jump may rightly do nothing until the landing.
  const all = rows.filter(([, r]) => r.ms.length).map(([, r]) => Math.min(...r.ms));
  const dead = rows.filter(([, r]) => r.answered === 0).map(([code, r]) => `${code} (0 of ${r.presses})`);
  const sum = rows.filter(([, r]) => r.answered).map(([code, r]) => `${code} ${r.answered} of ${r.presses}`).join(", ");
  if (!rows.length) note("feel", "no key was pressed while the run was on, so the answer to keys was not measured");
  else if (!all.length) fail("feel", `the player answered none of the keys of the play (${dead.join(", ")}). Move the player on the frame its key goes down.`);
  else if (median(all) > 100) fail("feel", `keys answered slowly: ${median(all).toFixed(0)} ms from a key going down to the player moving (${sum}). Set the velocity on the frame the key goes down, not through a slow ramp; aim under 50 ms.`);
  else ok("feel", `keys answered in ${median(all).toFixed(0)} ms: ${sum}`);
  if (dead.length && all.length) note("feel", `no answer to ${dead.join(", ")}: a key the play presses that does nothing is a lost press; give the up arrow and space the game's main action when it has one`);
  const d0 = events.find((e) => DEATH.has(e.kind));
  if (d0) {
    const what = d0.kind === "swap" ? feedbackIn(rec.frames, d0.t - 500, d0.t - 1) : feedbackIn(rec.frames, d0.t - 50, d0.t + 400);
    if (what) ok("feel", `the crash shows: ${what} within 0.4 s`);
    else fail("feel", `the crash showed nothing: no shake, flash, burst, or tween within 0.4 s of the player dying (${fmt(d0.t - t0)} after the start). A player must see the hit: shake the camera, flash, or burst particles (game-feel).`);
  }
  const pkAll = pickupEvents(events, rec.frames);
  if (opts.pickups && pkAll.list.length) {
    const bare = pkAll.list.filter((e) => !feedbackIn(rec.frames, e.t - 20, e.t + 200));
    if (bare.length) fail("feel", `${bare.length} of ${pkAll.list.length} pickups showed nothing but the count changing. Give each pickup a pop, a burst, or a +1 that floats away (game-feel).`);
    else ok("feel", `every pickup shows (${pkAll.list.length} of ${pkAll.list.length})`);
  }
  if (over.kind === "swap") {
    fail("feel", "no game over message: the run starts over at once with no word of what happened. Show the game over for a moment, with the score and the key that plays again.");
  } else {
    const before = rec.texts.filter((s) => s.t < (d0?.t ?? over.t)).at(-1);
    const had = new Set(before ? before.items.map((o) => o.text) : []);
    const fresh = rec.texts.filter((s) => s.t > over.t + 500).slice(0, 2).flatMap((s) => s.items).filter((o) => !had.has(o.text));
    const scale = geo.w / geo.W;
    const big = fresh.filter((o) => (o.b - o.t) * scale >= 14 && o.l >= -1 && o.r <= geo.W + 1 && o.t >= -1 && o.b <= geo.H + 1);
    if (!fresh.length) fail("feel", "no game over message: no new text came up when the run ended. Show the game over with the score and the key that plays again.");
    else if (!big.length) fail("feel", `the game over text is too small or cut off: "${fresh[0].text}" is ${((fresh[0].b - fresh[0].t) * scale).toFixed(0)} px tall in the 1440x900 window. Make it at least 14 px tall on screen and inside the canvas.`);
    else ok("feel", `the game over says "${big[0].text}"`);
  }
  return geo;
}

/** Starts the game on a 390x844 phone and returns the texts it cuts off. */
async function lookOnPhone(browser, url, opts, shots, network, errors) {
  const phone = await openPage(browser, url, PHONE, opts.player, network);
  errors.push(...phone.errors.filter((e) => !errors.includes(e)));
  try {
    if (!phone.found) return { list: [], windowCuts: false };
    const geo = await phone.page.evaluate(() => window.__playCheck.geometry());
    await sleep(phone.page, 1000);
    await clickCanvas(phone.page);
    await tap(phone.page, opts.start);
    await sleep(phone.page, 1500);
    await phone.textsNow();
    await sleep(phone.page, 300);
    await phone.textsNow();
    await phone.page.screenshot({ path: join(shots, "phone.png") });
    return clippedTexts(phone.rec.texts, geo);
  } finally {
    await phone.context.close();
  }
}

export async function main(argv) {
  let opts;
  try {
    opts = parseArgs(argv);
  } catch (e) {
    if (e instanceof Usage) {
      console.error(e.message ? `${e.message}\n\n${USAGE}` : USAGE);
      return 2;
    }
    throw e;
  }
  const chromium = await loadChromium(opts.playwright);
  if (!chromium) {
    console.error("cannot run: node cannot find Playwright. Pass --playwright <the playwright package folder>, set NODE_PATH to the node_modules folder that holds it, or install it (npm i -D playwright).");
    return 2;
  }
  let url;
  let server = null;
  let label;
  if (/^https?:\/\//.test(opts.target)) {
    url = opts.target;
    label = url;
  } else {
    const p = resolve(opts.target);
    const index = existsSync(p) && statSync(p).isDirectory() ? join(p, "index.html") : p;
    if (!existsSync(index)) {
      console.error(`cannot run: there is no ${opts.target}${index !== p ? "/index.html" : ""}`);
      return 2;
    }
    label = basename(index);
    if (opts.file) url = pathToFileURL(index).href;
    else {
      server = await serve(dirname(index));
      url = server.url + encodeURIComponent(basename(index));
    }
  }
  let browser;
  try {
    browser = await chromium.launch({ args: GPU_ARGS });
  } catch (e) {
    server?.close();
    console.error(`cannot run: Playwright's Chromium did not start (${e.message.split("\n")[0]}). Install it with: npx playwright install chromium`);
    return 2;
  }
  const shots = shotsDir(opts.shots);
  const out = { lines: [], feel: [] };
  const mark = (word) => (to, text) => out[to].push(`  ${word.padEnd(4)}  ${text}`);
  const say = { ok: mark("ok"), fail: mark("FAIL"), note: mark("note") };
  const network = [];
  const errors = [];
  try {
    const desk = await openPage(browser, url, DESKTOP, opts.player, network);
    errors.push(...desk.errors);
    try {
      if (!desk.found) {
        say.fail("lines", "no Phaser game was found on the page. The check finds a game made from a Phaser loaded by a script tag; a bundled game is found when the page sets window.game to it.");
      } else {
        const geo = await playDesktop(desk, opts, shots, say);
        const desktop = clippedTexts(desk.rec.texts, geo);
        const phone = await lookOnPhone(browser, url, opts, shots, network, errors);
        const clips = [...desktop.list.map((c) => ({ ...c, on: "in the 1440x900 window" })), ...phone.list.map((c) => ({ ...c, on: "on a 390x844 phone" }))];
        if (clips.length) {
          const fit = desktop.windowCuts || phone.windowCuts ? " The window cuts the canvas: give the game scale: { mode: Phaser.Scale.FIT, autoCenter: Phaser.Scale.CENTER_BOTH }." : " Set the text's origin and position so the whole text sits inside the canvas.";
          say.fail("lines", `HUD text is cut off: ${clips.slice(0, 3).map((c) => `"${c.text}" runs ${c.px} px past ${c.where} ${c.on}`).join("; ")}.${fit}`);
        } else say.ok("lines", "every text fits inside the canvas, in the 1440x900 window and on a 390x844 phone");
        if (desk.rec.error) say.note("lines", `the check's own probe hit an error while reading the game: ${desk.rec.error.split("\n")[0]}`);
      }
    } finally {
      await desk.context.close();
    }
  } finally {
    await browser.close();
    server?.close();
  }
  if (network.length) say.fail("lines", `the page asked another site for ${[...new Set(network)].slice(0, 2).join(", ")}; the check's browser, like the film's, has no network. Put the file in the project and load it from there.`);
  if (errors.length) say.fail("lines", `the console showed ${errors.length} error${errors.length > 1 ? "s" : ""}: ${[...new Set(errors)].slice(0, 2).join(" | ")}`);
  else say.ok("lines", "the console stayed free of errors");
  const failed = [...out.lines, ...out.feel].filter((l) => l.startsWith("  FAIL")).length;
  const text = [`Play check of ${label}${server ? ", served from its folder" : ""}, in a 1440x900 window`, ...out.lines];
  if (out.feel.length) text.push("Feel", ...out.feel);
  text.push(`Screenshots: ${shown(shots)}`);
  text.push(failed ? `${failed} check${failed > 1 ? "s" : ""} failed. Fix ${failed > 1 ? "them" : "it"} and run the check again; the game is not done while a line says FAIL.` : "Every check passed.");
  console.log(text.join("\n"));
  return failed ? 1 : 0;
}

if (import.meta.url === pathToFileURL(process.argv[1] ?? "").href) {
  main(process.argv.slice(2)).then(
    (code) => process.exit(code),
    (e) => {
      console.error(`cannot run: ${e.stack ?? e}`);
      process.exit(2);
    },
  );
}
