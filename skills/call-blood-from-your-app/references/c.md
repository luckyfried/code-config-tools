# C

Two ways:

- **Link the static library.** Simplest, on Linux and Apple silicon Macs. One file, nothing to find at start. Include
  `mylib.h`, call the functions directly, and keep a build option that leaves Blood out.
- **Load the shared library while the app runs.** Needed on Windows and Intel Macs, and anywhere the app must start
  without the file. The wrapper below does this, and only this.

```sh
cc -std=c11 app.c libmylib.a -o app                        # static; add -lm on Linux if it uses floating point
cc -std=c11 app.c blood_mylib.c -ldl -o app                # loaded at run time
```

With glibc before 2.34, add `-pthread -ldl` to either.

## `blood_mylib.h`

```c
#pragma once
#include <stddef.h>
#include <stdint.h>

enum { BLOOD_OK = 0, BLOOD_UNAVAILABLE = 1, BLOOD_TRAP = 2, BLOOD_REFUSED = 3, BLOOD_NO_MEMORY = 4,
       BLOOD_BAD_STATUS = 5 };

typedef struct {
    int kind;           /* one of the values above */
    int32_t detail;     /* trap code or Blood status */
    char message[1025];
} blood_error;

/* Call once at start, before other threads use the library. `path` must be absolute. */
int blood_load(const char *path, blood_error *err);

/* n items, n + 1 offsets. `data_len` is the real size of `data`. On BLOOD_OK the caller
   frees *out. `out_offsets` has n + 1 places. */
int blood_transform(const uint8_t *data, size_t data_len, const uint64_t *offsets, size_t n, size_t first_capacity,
                    uint8_t **out, uint64_t *out_offsets, blood_error *err);

unsigned long long blood_call_count(void);
```

## `blood_mylib.c`

```c
#include "blood_mylib.h"
#include <stdatomic.h>
#include <stdio.h>
#include <stdlib.h>
#ifdef _WIN32
#include <windows.h>
#else
#include <dlfcn.h>
#endif

#define ABI_VERSION 1u

typedef int32_t (*transform_fn)(const uint8_t *, size_t, const uint64_t *, size_t,
                                uint8_t *, size_t, uint64_t *, size_t, uint64_t *);
typedef uint32_t (*version_fn)(void);
typedef int32_t (*trap_code_fn)(void);
typedef const char *(*trap_msg_fn)(void);

static transform_fn transform;
static trap_code_fn trap_code;
static trap_msg_fn trap_msg;
static atomic_ullong calls;

static int fail(blood_error *err, int kind, int32_t detail, const char *text) {
    err->kind = kind;
    err->detail = detail;
    snprintf(err->message, sizeof err->message, "%s", text ? text : "");
    return kind;
}

#ifdef _WIN32
#define FIND(slot, type, name) ((slot) = (type)(void (*)(void))GetProcAddress(lib, (name)))
#else
#define FIND(slot, type, name) (*(void **)&(slot) = dlsym(lib, (name)))
#endif

int blood_load(const char *path, blood_error *err) {
    char text[1025];
#ifdef _WIN32
    /* For a path that is not plain ASCII, use LoadLibraryExW with a wide string. */
    HMODULE lib = LoadLibraryExA(path, NULL, LOAD_LIBRARY_SEARCH_DLL_LOAD_DIR | LOAD_LIBRARY_SEARCH_DEFAULT_DIRS);
    if (!lib) {
        snprintf(text, sizeof text, "cannot load %s: Windows error %lu", path, GetLastError());
        return fail(err, BLOOD_UNAVAILABLE, 0, text);
    }
#else
    void *lib = dlopen(path, RTLD_NOW | RTLD_LOCAL);
    if (!lib) return fail(err, BLOOD_UNAVAILABLE, 0, dlerror());
#endif
    version_fn version;
    transform_fn found;
    FIND(version, version_fn, "mylib_abi_version");
    FIND(found, transform_fn, "mylib_transform");
    FIND(trap_code, trap_code_fn, "mylib_last_trap_code");
    FIND(trap_msg, trap_msg_fn, "mylib_last_trap_msg");
    if (!version || !found || !trap_code || !trap_msg) {
        snprintf(text, sizeof text, "%s lacks a function this app needs", path);
        return fail(err, BLOOD_UNAVAILABLE, 0, text);
    }
    uint32_t v = version();
    int32_t code = trap_code();
    if (code != 0) return fail(err, BLOOD_TRAP, code, trap_msg());
    if (v != ABI_VERSION) {
        snprintf(text, sizeof text, "%s has version %u, expected %u", path, (unsigned)v, ABI_VERSION);
        return fail(err, BLOOD_UNAVAILABLE, 0, text);
    }
    transform = found; /* set last: not NULL means ready. The library is never unloaded. */
    return err->kind = BLOOD_OK;
}

int blood_transform(const uint8_t *data, size_t data_len, const uint64_t *offsets, size_t n, size_t first_capacity,
                    uint8_t **out, uint64_t *out_offsets, blood_error *err) {
    size_t capacity = first_capacity;
    *out = NULL;
    if (!transform) return fail(err, BLOOD_UNAVAILABLE, 0, "the Blood library is not loaded");
    for (int attempt = 0; attempt < 2; attempt++) {
        uint64_t needed = 0;
        uint8_t *buffer = malloc(capacity ? capacity : 1);
        if (!buffer) return fail(err, BLOOD_NO_MEMORY, 0, "out of memory");
        atomic_fetch_add(&calls, 1);
        int32_t status = transform(data, data_len, offsets, n + 1,
                                   buffer, capacity, out_offsets, n + 1, &needed);
        int32_t code = trap_code(); /* same thread, straight after the call */
        if (code != 0) {
            fail(err, BLOOD_TRAP, code, trap_msg());
            free(buffer);
            return BLOOD_TRAP;
        }
        if (status == 1) {
            *out = buffer;
            return err->kind = BLOOD_OK;
        }
        free(buffer);
        if (status < 0) return fail(err, BLOOD_REFUSED, status, "Blood refused the input");
        if (status != 2) return fail(err, BLOOD_BAD_STATUS, status, "unexpected Blood status");
        if (needed > SIZE_MAX) return fail(err, BLOOD_NO_MEMORY, 0, "the result is too large");
        capacity = (size_t)needed;
    }
    return fail(err, BLOOD_BAD_STATUS, 2, "Blood asked for more room twice");
}

unsigned long long blood_call_count(void) { return atomic_load(&calls); }
```

The switch: read `APP_BLOOD` once in `main`. For `auto` and `require`, call `blood_load`. On failure, print `message` to
standard error. Then use the original for `auto` with `BLOOD_UNAVAILABLE`, and exit with an error otherwise. Branch in the
one function callers already use. There, run the original on the batch after `BLOOD_REFUSED`, and return any other error.

## Find the library

Build the absolute path from the program's own location, never from the current directory.

- **Linux.** A path with a slash is opened as is. If you link to a shared library instead, link the app with
  `-Wl,-rpath,'$ORIGIN/../lib'` and check it with `readelf -d app`. Do not rely on `LD_LIBRARY_PATH`.
- **macOS.** `dlopen` with a full path needs no install name. If you link instead, Blood has already set the install
  name to `@rpath/` and the file name it built, so link the app with `-Wl,-rpath,@loader_path/../lib`.
- **Windows.** Pass a full path with backslashes to `LoadLibraryEx`. With a relative path, the behavior of the flags above is
  undefined. A bare name searches the app's folder and then others, up to `PATH`.

## Rules

- The function pointer types above repeat the header by hand. Also include `mylib.h` in one test file and assign each
  function to its pointer type, so the compiler reports a mismatch. The header checks struct layout itself.
- C++ code must not throw through Blood. Catch in every callback.
- Free only what the wrapper allocated with `malloc`.
- Run the checks once under the compiler's address checker (`-fsanitize=address` in Clang and GCC). It sees the wrapper's
  buffers, though not code inside the Blood library.
