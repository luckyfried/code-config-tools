# Node.js

| Way | Use it when | Cost |
|---|---|---|
| WebAssembly, `wasm32-unknown-unknown` | Default. One file for every system, no compiler at install | One thread, 128-bit SIMD, 4 GiB of memory at most, data is copied in and out |
| Native library through a Node-API addon | WebAssembly is measured too slow, or the work needs threads | A C toolchain and one build per system |

Blood's guide documents both WebAssembly targets and the native libraries. It has no Node addon of its own. Choose
`wasm32-unknown-unknown` over `wasm32-wasip1`: it needs no imports, while the other needs Node's experimental `node:wasi`.

Build without `--rt-prefix` for WebAssembly; each instance has its own memory and names.

## WebAssembly: `mylib-blood.js`

```js
'use strict';
const fs = require('node:fs');
const path = require('node:path');

const ABI_VERSION = 1;

class BloodUnavailable extends Error {}
class BloodTrap extends Error {}
class BloodRefused extends Error {}  // the caller runs the original on that batch

class Library {
  constructor(file) {
    this.file = path.resolve(file);
    this.calls = 0;
    this.exports = null;
    try {
      this.module = new WebAssembly.Module(fs.readFileSync(this.file));
      this.start();
    } catch (error) {
      if (error instanceof WebAssembly.RuntimeError) {
        throw new BloodTrap(`Blood trap at start: ${error.message}`, { cause: error });
      }
      throw new BloodUnavailable(`cannot use ${this.file}: ${error.message}`, { cause: error });
    }
  }

  start() {
    const e = new WebAssembly.Instance(this.module, {}).exports;
    e.__wasm_call_ctors?.(); // once per instance
    for (const name of ['mylib_abi_version', 'mylib_transform', 'blood_alloc', 'blood_free']) {
      if (typeof e[name] !== 'function') throw new Error(`no function ${name}`);
    }
    const found = e.mylib_abi_version() >>> 0;
    if (found !== ABI_VERSION) throw new Error(`version ${found}, expected ${ABI_VERSION}`);
    this.exports = e;
  }

  // One crossing. `offsets` is a BigUint64Array. The results are copies.
  rawTransform(data, offsets, capacity) {
    if (capacity >>> 0 !== capacity) throw new RangeError(`bad capacity ${capacity}`);
    if (!this.exports) this.start();
    const e = this.exports;
    const blocks = [];
    const alloc = (size) => {
      const room = Math.max(size, 1);
      const at = e.blood_alloc(room, 16) >>> 0;
      if (at === 0) throw new RangeError(`Blood could not allocate ${room} bytes`);
      blocks.push([at, room]);
      return at;
    };
    const free = () => { for (const [at, size] of blocks) e.blood_free(at, size); };

    try {
      const dataAt = alloc(data.length);
      const offsetsAt = alloc(offsets.byteLength);
      const outAt = alloc(capacity);
      const endsAt = alloc(offsets.byteLength);
      const neededAt = alloc(8);
      // Make views only now: an allocation can grow the memory, which empties older views.
      new Uint8Array(e.memory.buffer, dataAt, data.length).set(data);
      new BigUint64Array(e.memory.buffer, offsetsAt, offsets.length).set(offsets);

      let status;
      this.calls += 1;
      try {
        status = e.mylib_transform(dataAt, data.length, offsetsAt, offsets.length,
          outAt, capacity, endsAt, offsets.length, neededAt);
      } catch (error) {
        this.exports = null; // its memory may be half changed; the next call starts a new instance
        throw new BloodTrap(`Blood trap: ${error.message}`, { cause: error });
      }
      // The call can grow the memory too, so make new views again.
      const needed = Number(new BigUint64Array(e.memory.buffer, neededAt, 1)[0]);
      const done = status === 1;
      const out = done ? new Uint8Array(e.memory.buffer, outAt, needed).slice() : null;
      const ends = done ? new BigUint64Array(e.memory.buffer, endsAt, offsets.length).slice() : null;
      return { status, needed, out, ends };
    } catch (error) {
      if (error instanceof WebAssembly.RuntimeError) this.exports = null; // a trap while allocating
      throw error;
    } finally {
      if (this.exports === e) free(); // never call into an instance that trapped
    }
  }

  // items: an array of Buffer or Uint8Array. Returns an array of Uint8Array.
  transform(items, capacity) {
    const data = Buffer.concat(items);
    const offsets = new BigUint64Array(items.length + 1);
    let end = 0;
    items.forEach((item, i) => { end += item.length; offsets[i + 1] = BigInt(end); });
    let r = this.rawTransform(data, offsets, capacity ?? data.length);
    if (r.status === 2) r = this.rawTransform(data, offsets, r.needed);
    if (r.status < 0) throw new BloodRefused(`Blood refused the input, status ${r.status}`);
    if (r.status !== 1) throw new Error(`unexpected status ${r.status}`);
    return items.map((_, i) => r.out.subarray(Number(r.ends[i]), Number(r.ends[i + 1])));
  }
}

// Returns a Library, or null when the app should use the original.
function load() {
  const mode = process.env.APP_BLOOD ?? 'off';
  if (!['off', 'auto', 'require'].includes(mode)) {
    throw new Error(`APP_BLOOD must be off, auto or require, not ${mode}`);
  }
  if (mode === 'off') return null;
  try {
    return new Library(process.env.APP_BLOOD_LIB ?? path.join(__dirname, 'mylib.wasm'));
  } catch (error) {
    if (mode === 'require' || !(error instanceof BloodUnavailable)) throw error;
    process.emitWarning(`using the original code: ${error.message}`);
    return null;
  }
}

module.exports = { load, Library, BloodTrap, BloodRefused, BloodUnavailable };
```

In an ES module, build the path with `new URL('./mylib.wasm', import.meta.url)`. If the app is bundled, tell the bundler to copy
the `.wasm` file, and run check 4 on the bundle.

## WebAssembly rules

- A `u32` result looks signed in JavaScript. Use `x >>> 0`. A `u64` is a `BigInt`; convert it with `Number` only when it is at
  most `Number.MAX_SAFE_INTEGER`.
- A pointer to `u64` data must be a multiple of 8. `blood_alloc(size, 16)` gives that.
- Read results only through views made after the call. Copy them before `blood_free`.
- Catch the trap and start a new instance. For check 1, also confirm that the call after the trap runs on a different instance.
- WebAssembly memory grows and never shrinks. For check 2, watch `exports.memory.buffer.byteLength`: it must be level after
  the largest job. To give memory back, drop the instance.
- The call blocks the event loop. For long jobs, use a worker thread with its own `Library`.
- Encode text with `Buffer.from(text, 'utf8')`. This replaces a lone surrogate with U+FFFD. If that matters, test
  `text.isWellFormed()` first.

## Native addon

Use Node-API from C, so one build works across Node versions. Follow [c.md](c.md) for the inside: link the static library
where it exists, and load the shared one by path elsewhere.

- Take `Uint8Array` and `BigUint64Array` arguments. Get pointer and length with `napi_get_typedarray_info`, and check type and
  length before the call. For length 0 the pointer can be anything, so pass `NULL`.
- Read the trap code in the same C function as the call. On a trap, throw with `napi_throw_error` and return `NULL`.
- For asynchronous work with `napi_create_async_work`, call Blood **and** read the trap code inside `execute`, since that
  runs on another thread. Store the code and a copy of the message, then reject in `complete`. Do not use Node-API values in
  `execute`. Copy the inputs first, or hold references and make sure nobody changes them.
- Load the `.node` file inside `try`, so a missing one can fall back.
- Build with `--rt-prefix`.
