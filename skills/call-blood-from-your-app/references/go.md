# Go

On Linux and Apple silicon Macs, link the static library with cgo. The result is one file, so nothing has to be found at
start. On Windows and Intel Macs there is no static library; see the end of this file.

A goroutine can move to another operating system thread between two cgo calls, and the trap code belongs to the thread.
So call Blood and read the trap code inside **one** C function.

Layout, in one Go package:

```text
mylib.go        the switch and the original
blood_on.go     needs the build tag "blood"
blood_off.go    everything else
mylib.h
lib/linux_amd64/libmylib.a   (one folder per system; keep no shared library in it)
```

## `blood_on.go`

```go
//go:build blood && cgo && ((linux && (amd64 || arm64)) || (darwin && arm64))

package mylib

/*
#cgo linux,amd64 LDFLAGS: -L${SRCDIR}/lib/linux_amd64 -lmylib -lm -ldl -pthread
#cgo linux,arm64 LDFLAGS: -L${SRCDIR}/lib/linux_arm64 -lmylib -lm -ldl -pthread
#cgo darwin,arm64 LDFLAGS: -L${SRCDIR}/lib/darwin_arm64 -lmylib
#include <stdint.h>
#include <stdio.h>
#include "mylib.h"

typedef struct {
	int32_t status;
	int32_t trap;
	uint64_t needed;
	char message[1025];
} mylib_result;

static void mylib_read_trap(mylib_result *r) {
	r->message[0] = 0;
	r->trap = mylib_last_trap_code();
	if (r->trap != 0) {
		const char *m = mylib_last_trap_msg();
		snprintf(r->message, sizeof r->message, "%s", m ? m : "");
	}
}

static uint32_t mylib_version_checked(mylib_result *r) {
	uint32_t version = mylib_abi_version();
	mylib_read_trap(r);
	return version;
}

static void mylib_transform_checked(
	const uint8_t *data, size_t data_len, const uint64_t *offsets, size_t offsets_len,
	uint8_t *out, size_t out_len, uint64_t *out_offsets, mylib_result *r) {
	r->needed = 0;
	r->status = mylib_transform(data, data_len, offsets, offsets_len,
		out, out_len, out_offsets, offsets_len, &r->needed);
	mylib_read_trap(r);
}
*/
import "C"

import (
	"fmt"
	"math"
	"unsafe"
)

const abiVersion = 1

func bloodCheck() error {
	var r C.mylib_result
	v := uint32(C.mylib_version_checked(&r))
	if r.trap != 0 {
		return &TrapError{Code: int32(r.trap), Message: C.GoString(&r.message[0])}
	}
	if v != abiVersion {
		return fmt.Errorf("linked Blood library has version %d, expected %d", v, abiVersion)
	}
	return nil
}

// rawTransform crosses into Blood once.
func rawTransform(data []byte, offsets []uint64, out []byte, outOffsets []uint64) (int32, uint64, error) {
	if len(outOffsets) != len(offsets) {
		return 0, 0, fmt.Errorf("outOffsets has %d entries, expected %d", len(outOffsets), len(offsets))
	}
	var r C.mylib_result
	bloodCalls.Add(1)
	C.mylib_transform_checked(
		(*C.uint8_t)(unsafe.SliceData(data)), C.size_t(len(data)),
		(*C.uint64_t)(unsafe.SliceData(offsets)), C.size_t(len(offsets)),
		(*C.uint8_t)(unsafe.SliceData(out)), C.size_t(len(out)),
		(*C.uint64_t)(unsafe.SliceData(outOffsets)), &r)
	if r.trap != 0 {
		return 0, 0, &TrapError{Code: int32(r.trap), Message: C.GoString(&r.message[0])}
	}
	return int32(r.status), uint64(r.needed), nil
}

func bloodTransform(items [][]byte) ([][]byte, error) {
	total := 0
	for _, item := range items {
		total += len(item)
	}
	data := make([]byte, 0, total)
	offsets := make([]uint64, 1, len(items)+1)
	for _, item := range items {
		data = append(data, item...)
		offsets = append(offsets, uint64(len(data)))
	}
	out := make([]byte, total)
	ends := make([]uint64, len(offsets))
	status, needed, err := rawTransform(data, offsets, out, ends)
	if err == nil && status == 2 {
		if needed > math.MaxInt {
			return nil, fmt.Errorf("Blood asked for %d bytes", needed)
		}
		out = make([]byte, int(needed))
		status, _, err = rawTransform(data, offsets, out, ends)
	}
	if err != nil {
		return nil, err
	}
	if status < 0 {
		return nil, fmt.Errorf("%w, status %d", errRefused, status)
	}
	if status != 1 {
		return nil, fmt.Errorf("unexpected Blood status %d", status)
	}
	result := make([][]byte, len(items))
	for i := range result {
		result[i] = out[ends[i]:ends[i+1]:ends[i+1]]
	}
	return result, nil
}
```

## `blood_off.go`

```go
//go:build !(blood && cgo && ((linux && (amd64 || arm64)) || (darwin && arm64)))

package mylib

import "errors"

func bloodCheck() error { return errors.New("this build has no Blood library") }

func bloodTransform([][]byte) ([][]byte, error) { return nil, bloodCheck() }
```

## `mylib.go`

```go
package mylib

import (
	"errors"
	"fmt"
	"log"
	"os"
	"sync/atomic"
)

type TrapError struct {
	Code    int32
	Message string
}

func (e *TrapError) Error() string { return fmt.Sprintf("Blood trap %d: %s", e.Code, e.Message) }

var errRefused = errors.New("Blood refused the input")
var bloodCalls atomic.Int64
var useBlood bool

// Init reads the switch. Call it once at start and handle the error.
func Init() error {
	useBlood = false
	switch mode := os.Getenv("APP_BLOOD"); mode {
	case "", "off":
		return nil
	case "auto", "require":
		if err := bloodCheck(); err != nil {
			var trap *TrapError
			if mode == "require" || errors.As(err, &trap) {
				return err
			}
			log.Printf("using the original code: %v", err)
			return nil
		}
		useBlood = true
		return nil
	default:
		return fmt.Errorf("APP_BLOOD must be off, auto or require, not %q", mode)
	}
}

func TransformAll(items [][]byte) ([][]byte, error) {
	if useBlood {
		result, err := bloodTransform(items)
		if !errors.Is(err, errRefused) {
			return result, err
		}
		// Refused: the original raises its own error at the right item.
	}
	return transformAllOriginal(items)
}
```

Build with `CGO_ENABLED=1 go build -tags blood`. Test both `go test ./...` and
`APP_BLOOD=require go test -count=1 -tags blood ./...`; `TestMain` must call `Init`.

## Rules

- Go turns cgo off when it builds for another system, and the `blood` files then drop out. Set `CGO_ENABLED=1` and
  `CC` to a C compiler for the target. Without the `require` check you would ship the original unnoticed.
- Go memory passed to C is held in place for the length of the call. It must not contain Go pointers, and Blood must not keep
  the address. Pass `[]byte` and `[]uint64`, never `[][]byte` or `[]string`.
- Do not add `#cgo nocallback` if Blood calls back into Go.
- Every cgo call has a fixed cost and holds an operating system thread. Many goroutines in long calls make many threads. Limit
  them with a semaphore.
- A linked library has no "missing file" case at start. For check 5, build without the tag and test `auto` and `require`.
- A fully static musl binary works with the musl static library and a musl C compiler. Build the library for the musl
  target.

## Windows and Intel Mac

Load the shared library at run time. On Intel Macs, use `dlopen` inside the C part, as in [c.md](c.md), and keep the call and the
trap read in one C function.

On Windows, `syscall` can load it without cgo. The two calls are separate there, so lock the thread:

```go
const abiVersion = 1

var transform, trapCode *syscall.Proc

// loadBlood runs once, from bloodCheck.
func loadBlood(absolutePath string) error {
	dll, err := syscall.LoadDLL(absolutePath)
	if err != nil {
		return err
	}
	version, err := dll.FindProc("mylib_abi_version")
	if err != nil {
		return err
	}
	if trapCode, err = dll.FindProc("mylib_last_trap_code"); err != nil {
		return err
	}
	if transform, err = dll.FindProc("mylib_transform"); err != nil {
		return err
	}
	runtime.LockOSThread()
	defer runtime.UnlockOSThread()
	found, _, _ := version.Call()
	if code, _, _ := trapCode.Call(); int32(code) != 0 {
		return &TrapError{Code: int32(code)}
	}
	if uint32(found) != abiVersion {
		return fmt.Errorf("%s has version %d, expected %d", absolutePath, uint32(found), abiVersion)
	}
	return nil
}

// In rawTransform:
var needed uint64
runtime.LockOSThread()
defer runtime.UnlockOSThread()
status, _, _ := transform.Call(
	uintptr(unsafe.Pointer(unsafe.SliceData(data))), uintptr(len(data)),
	uintptr(unsafe.Pointer(unsafe.SliceData(offsets))), uintptr(len(offsets)),
	uintptr(unsafe.Pointer(unsafe.SliceData(out))), uintptr(len(out)),
	uintptr(unsafe.Pointer(unsafe.SliceData(outOffsets))), uintptr(len(outOffsets)),
	uintptr(unsafe.Pointer(&needed)))
if code, _, _ := trapCode.Call(); int32(code) != 0 {
	return 0, 0, &TrapError{Code: int32(code)}
}
return int32(status), needed, nil
```

Convert each pointer to `uintptr` inside the call expression, as above, never in a variable first. Build the path from
`os.Executable()` and pass it whole; a bare name searches other folders. Ignore the third result of `Call`; it is the
Windows last error, not a Blood error.
