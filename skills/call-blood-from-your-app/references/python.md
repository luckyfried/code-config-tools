# Python

Use `ctypes` from the standard library with a shared library. No compiler is needed where the app runs.
This does not work on musl Linux, because Blood makes no shared library there.

Save this as one module, `mylib_blood.py`, and put the library beside it in the package.

```python
import ctypes
import os
import sys
import threading
import warnings
from array import array
from itertools import accumulate
from pathlib import Path

ABI_VERSION = 1
FILE_NAME = {"win32": "mylib.dll", "darwin": "libmylib.dylib"}.get(sys.platform, "libmylib.so")
SIZE_T_MAX = ctypes.c_size_t(-1).value


class BloodUnavailable(RuntimeError):
    """The library is missing, does not load, or has another version."""


class BloodTrap(RuntimeError):
    def __init__(self, code, message):
        super().__init__(f"Blood trap {code}: {message}")
        self.code = code


class BloodRefused(ValueError):
    """Blood returned a negative status for the batch."""


class Library:
    def __init__(self, path):
        self.path = Path(path).resolve()
        self.calls = 0
        self._count_lock = threading.Lock()
        try:
            lib = ctypes.CDLL(str(self.path))
            self._bind(lib)
        except (OSError, AttributeError) as error:
            raise BloodUnavailable(f"cannot use {self.path}: {error}") from error

    def _bind(self, lib):
        u64_p = ctypes.POINTER(ctypes.c_uint64)
        size = ctypes.c_size_t
        version = lib.mylib_abi_version
        version.argtypes = ()
        version.restype = ctypes.c_uint32
        self._trap_code = lib.mylib_last_trap_code
        self._trap_code.argtypes = ()
        self._trap_code.restype = ctypes.c_int32
        self._trap_msg = lib.mylib_last_trap_msg
        self._trap_msg.argtypes = ()
        self._trap_msg.restype = ctypes.c_char_p
        found = version()
        self._check_trap()
        if found != ABI_VERSION:  # before the other names, which another version may lack
            raise BloodUnavailable(f"{self.path} has version {found}, expected {ABI_VERSION}")
        self._transform = lib.mylib_transform
        self._transform.argtypes = (
            ctypes.c_char_p, size, u64_p, size,
            ctypes.POINTER(ctypes.c_char), size, u64_p, size, u64_p,
        )
        self._transform.restype = ctypes.c_int32

    def _check_trap(self):
        """Call on the same thread, before anything else calls the library."""
        code = self._trap_code()
        if code:
            raise BloodTrap(code, (self._trap_msg() or b"").decode("utf-8", "replace"))

    def raw_transform(self, data, offsets, capacity):
        """One crossing. Returns (status, needed, out, out_offsets)."""
        if capacity < 0:
            raise ValueError(f"capacity must not be negative: {capacity}")
        in_offsets = (ctypes.c_uint64 * len(offsets)).from_buffer(offsets)
        out = bytearray(max(capacity, 1))
        out_view = (ctypes.c_char * len(out)).from_buffer(out)
        out_offsets = (ctypes.c_uint64 * len(offsets))()
        needed = ctypes.c_uint64(0)
        with self._count_lock:
            self.calls += 1
        status = self._transform(
            data, len(data), in_offsets, len(offsets),
            out_view, capacity, out_offsets, len(offsets), ctypes.byref(needed),
        )
        self._check_trap()
        return status, needed.value, out, out_offsets

    def transform(self, items, capacity=None):
        """items: a list of bytes. Returns a list of bytes of the same length."""
        data = b"".join(items)
        offsets = array("Q", accumulate((len(item) for item in items), initial=0))
        capacity = len(data) if capacity is None else capacity
        status, needed, out, ends = self.raw_transform(data, offsets, capacity)
        if status == 2:
            if needed > SIZE_T_MAX:
                raise MemoryError(f"Blood asked for {needed} bytes")
            status, needed, out, ends = self.raw_transform(data, offsets, needed)
        if status < 0:
            raise BloodRefused(f"Blood refused the input, status {status}")
        if status != 1:
            raise RuntimeError(f"unexpected status {status}")
        view = memoryview(out)
        positions = list(ends)
        return [bytes(view[a:b]) for a, b in zip(positions, positions[1:])]


def load():
    """Returns a Library, or None when the app should use the original."""
    mode = os.environ.get("APP_BLOOD", "off")
    if mode not in ("off", "auto", "require"):
        raise ValueError(f"APP_BLOOD must be off, auto or require, not {mode!r}")
    if mode == "off":
        return None
    path = os.environ.get("APP_BLOOD_LIB") or Path(__file__).resolve().parent / FILE_NAME
    try:
        return Library(path)
    except BloodUnavailable as error:
        if mode == "require":
            raise
        warnings.warn(f"using the original code: {error}", RuntimeWarning, stacklevel=2)
        return None
```

In the app, keep the original and choose once:

```python
_blood = None
if os.environ.get("APP_BLOOD", "off") != "off":
    import mylib_blood
    _blood = mylib_blood.load()

def transform_all(items):
    if _blood:
        try:
            return _blood.transform(items)
        except mylib_blood.BloodRefused:
            pass  # the original raises its own error at the right item
    return transform_all_original(items)
```

If callers handle one item at a time, change them to gather items and call `transform_all` once per batch. One item per
call can be slower than the original.

## Rules

- Set `argtypes` and `restype` for every function. Without them `ctypes` assumes a C `int` result, which cuts off a
  64-bit value.
- `ctypes` integers do not check for overflow. Check ranges yourself before you narrow a number.
- Set the capacity from what the function really produces. The input length is only a starting guess.
- `c_char_p` passes the bytes object's own memory, zero bytes included, because the length goes with it. Never use it for
  an output buffer; `bytes` must not change.
- Encode text once for the batch at the edge: `[s.encode("utf-8") for s in strings]`. This raises `UnicodeEncodeError` on a
  lone surrogate; run the original on that batch.
- Building one Python object per result can cost more than the Blood call. Where results are text, return the batch as one
  text and split it once. Use the positions instead when the separator can occur in the data.
- For numbers, pass an `array.array` with the matching type code, or any writable contiguous buffer, through
  `from_buffer`. Check `itemsize`. Do not build a `ctypes` array from a Python list item by item in a hot path.
- `CDLL` releases the interpreter lock during the call, so other Python threads run. Do not let one change an input
  buffer meanwhile. The call and the trap read stay on one thread because one Python thread runs both.
- Use `CDLL`, not `WinDLL`, on Windows too. Pass the full path. "WinError 126" can mean that another library
  this one needs is missing, not this file.
- Do not use `ctypes.util.find_library`. It searches the machine, not the app.
- With worker processes, call `load()` inside each worker, not before a fork.

## Package it

Add the library to the package's data files and build one wheel per system and processor. A wheel tagged as pure Python
would install the wrong file. Check 4: install the wheel in a new environment and import it from another directory.
