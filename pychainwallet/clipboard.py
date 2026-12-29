"""System clipboard. Textual OSC 52 is often dropped by terminals.

Holds CLIPBOARD and PRIMARY while the process is open. Wayland: wl-copy.
X11: libX11. macOS/Windows: pbcopy / clip.exe.
"""

from __future__ import annotations

import ctypes
import os
import shutil
import subprocess
import sys
import threading

_lock = threading.Lock()
_owner: "_XOwner | None" = None


def copy_text(text: str) -> bool:
    """True if the system clipboard accepted the text. Screens use ctx.copy_text."""
    if sys.platform == "darwin":
        return _macos(text)
    if sys.platform in ("win32", "cygwin"):
        return _windows(text)
    if _wayland(text):
        return True
    if _tool(text):
        return True
    return _x11(text)


def _macos(text: str) -> bool:
    # pbcopy needs LC_CTYPE=UTF-8 for non-Latin text.
    return _feed(["/usr/bin/pbcopy"], text.encode("utf-8"), {**os.environ, "LC_CTYPE": "UTF-8"})


def _windows(text: str) -> bool:
    # Full path: Windows would run a clip.exe from cwd first.
    root = os.environ.get("SystemRoot", r"C:\Windows")
    # clip.exe takes non-ASCII only as UTF-16.
    data = text.encode("ascii") if text.isascii() else text.encode("utf-16")
    return _feed([root + r"\System32\clip.exe"], data)


def _feed(argv: list[str], data: bytes, env: dict[str, str] | None = None) -> bool:
    """True if the program accepted the bytes."""
    try:
        done = subprocess.run(
            argv, input=data, env=env, timeout=3,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except (OSError, subprocess.SubprocessError):
        return False
    return done.returncode == 0


def _wayland(text: str) -> bool:
    if not os.environ.get("WAYLAND_DISPLAY"):
        return False
    exe = shutil.which("wl-copy")
    if exe is None:
        return False
    return _pipe([exe, "--foreground"], text)


def _tool(text: str) -> bool:
    xclip = shutil.which("xclip")
    if xclip is not None and _pipe([xclip, "-selection", "clipboard"], text):
        return True
    xsel = shutil.which("xsel")
    if xsel is not None and _pipe([xsel, "--clipboard", "--input"], text):
        return True
    return False


def _pipe(argv: list[str], text: str) -> bool:
    """Program reads stdin and stays the clipboard owner."""
    try:
        proc = subprocess.Popen(
            argv,
            stdin=subprocess.PIPE,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
        proc.stdin.write(text.encode("utf-8"))
        proc.stdin.close()
    except OSError:
        return False
    try:
        proc.wait(timeout=0.4)
    except subprocess.TimeoutExpired:
        return True
    return proc.returncode == 0


def _x11(text: str) -> bool:
    global _owner
    with _lock:
        if _owner is None:
            _owner = _XOwner()
        owner = _owner
    return owner.set(text)


class _XOwner:
    """X11 selection owner. Background thread while the wallet is open."""

    def __init__(self) -> None:
        self._text = b""
        self._text_lock = threading.Lock()
        self._ready = threading.Event()
        self._ok = False
        self._display = ctypes.c_void_p()
        self._window = 0
        self._clipboard = 0
        self._primary = 0
        self._utf8 = 0
        self._targets = 0
        self._string = 31
        self._plain: tuple[int, ...] = ()
        self._thread = threading.Thread(target=self._run, name="clipboard", daemon=True)
        self._thread.start()
        self._ready.wait(timeout=2)

    def set(self, text: str) -> bool:
        if not self._ok:
            return False
        data = text.encode("utf-8")
        with self._text_lock:
            self._text = data
        x11 = _lib()
        for selection in (self._clipboard, self._primary):
            x11.XSetSelectionOwner(self._display, selection, self._window, 0)
        x11.XFlush(self._display)
        return x11.XGetSelectionOwner(self._display, self._clipboard) == self._window

    def _run(self) -> None:
        try:
            self._open()
        except Exception:
            self._ok = False
        self._ready.set()
        if not self._ok:
            return
        x11 = _lib()
        buf = ctypes.create_string_buffer(256)
        while True:
            x11.XNextEvent(self._display, buf)
            kind = ctypes.c_int.from_buffer_copy(buf).value
            if kind == 30:
                self._answer(buf)

    def _open(self) -> None:
        x11 = _lib()
        self._on_error = _ERROR_HANDLER(_swallow)
        x11.XSetErrorHandler(self._on_error)
        if not x11.XInitThreads():
            return
        display = x11.XOpenDisplay(None)
        if not display:
            return
        screen = x11.XDefaultScreen(display)
        window = x11.XCreateSimpleWindow(
            display,
            x11.XDefaultRootWindow(display),
            0, 0, 1, 1, 0,
            x11.XBlackPixel(display, screen),
            x11.XWhitePixel(display, screen),
        )
        self._display = display
        self._window = window
        self._clipboard = x11.XInternAtom(display, b"CLIPBOARD", 0)
        self._primary = 1
        self._utf8 = x11.XInternAtom(display, b"UTF8_STRING", 0)
        self._targets = x11.XInternAtom(display, b"TARGETS", 0)
        self._plain = (
            x11.XInternAtom(display, b"text/plain", 0),
            x11.XInternAtom(display, b"text/plain;charset=utf-8", 0),
        )
        self._ok = True

    def _answer(self, buf: ctypes.Array) -> None:
        req = _SelectionRequest.from_buffer_copy(buf)
        prop = req.property
        if req.target == self._targets:
            atoms = (ctypes.c_ulong * 5)(
                self._targets, self._utf8, self._string, self._plain[0], self._plain[1],
            )
            self._put(req, prop, 4, 32, ctypes.cast(atoms, ctypes.POINTER(ctypes.c_ubyte)), 5)
        elif req.target in (self._utf8, self._string, *self._plain):
            with self._text_lock:
                data = self._text
            raw = ctypes.create_string_buffer(data)
            self._put(
                req, prop, self._utf8, 8,
                ctypes.cast(raw, ctypes.POINTER(ctypes.c_ubyte)), len(data),
            )
        else:
            prop = 0
            self._notify(req, prop)

    def _put(self, req, prop, typ, fmt, data, count) -> None:
        x11 = _lib()
        x11.XChangeProperty(self._display, req.requestor, prop, typ, fmt, 0, data, count)
        self._notify(req, prop)

    def _notify(self, req, prop) -> None:
        event = _SelectionNotify()
        event.type = 31
        event.send_event = 1
        event.display = self._display
        event.requestor = req.requestor
        event.selection = req.selection
        event.target = req.target
        event.property = prop
        event.time = req.time
        x11 = _lib()
        x11.XSendEvent(self._display, req.requestor, 0, 0, ctypes.byref(event))
        x11.XFlush(self._display)


def _swallow(_display, _event) -> int:
    return 0


_ERROR_HANDLER = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p)


class _SelectionRequest(ctypes.Structure):
    _fields_ = [
        ("type", ctypes.c_int),
        ("serial", ctypes.c_ulong),
        ("send_event", ctypes.c_int),
        ("display", ctypes.c_void_p),
        ("owner", ctypes.c_ulong),
        ("requestor", ctypes.c_ulong),
        ("selection", ctypes.c_ulong),
        ("target", ctypes.c_ulong),
        ("property", ctypes.c_ulong),
        ("time", ctypes.c_ulong),
    ]


class _SelectionNotify(ctypes.Structure):
    _fields_ = [
        ("type", ctypes.c_int),
        ("serial", ctypes.c_ulong),
        ("send_event", ctypes.c_int),
        ("display", ctypes.c_void_p),
        ("requestor", ctypes.c_ulong),
        ("selection", ctypes.c_ulong),
        ("target", ctypes.c_ulong),
        ("property", ctypes.c_ulong),
        ("time", ctypes.c_ulong),
    ]


_lib_lock = threading.Lock()
_lib_obj = None


def _lib():
    global _lib_obj
    with _lib_lock:
        if _lib_obj is None:
            lib = ctypes.CDLL("libX11.so.6")
            lib.XInitThreads.restype = ctypes.c_int
            lib.XOpenDisplay.argtypes = [ctypes.c_char_p]
            lib.XOpenDisplay.restype = ctypes.c_void_p
            lib.XDefaultScreen.argtypes = [ctypes.c_void_p]
            lib.XDefaultScreen.restype = ctypes.c_int
            lib.XDefaultRootWindow.argtypes = [ctypes.c_void_p]
            lib.XDefaultRootWindow.restype = ctypes.c_ulong
            lib.XBlackPixel.argtypes = [ctypes.c_void_p, ctypes.c_int]
            lib.XBlackPixel.restype = ctypes.c_ulong
            lib.XWhitePixel.argtypes = [ctypes.c_void_p, ctypes.c_int]
            lib.XWhitePixel.restype = ctypes.c_ulong
            lib.XCreateSimpleWindow.argtypes = [
                ctypes.c_void_p, ctypes.c_ulong,
                ctypes.c_int, ctypes.c_int, ctypes.c_uint, ctypes.c_uint, ctypes.c_uint,
                ctypes.c_ulong, ctypes.c_ulong,
            ]
            lib.XCreateSimpleWindow.restype = ctypes.c_ulong
            lib.XInternAtom.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_int]
            lib.XInternAtom.restype = ctypes.c_ulong
            lib.XSetSelectionOwner.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_ulong]
            lib.XGetSelectionOwner.argtypes = [ctypes.c_void_p, ctypes.c_ulong]
            lib.XGetSelectionOwner.restype = ctypes.c_ulong
            lib.XChangeProperty.argtypes = [
                ctypes.c_void_p, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_ulong,
                ctypes.c_int, ctypes.c_int, ctypes.POINTER(ctypes.c_ubyte), ctypes.c_int,
            ]
            lib.XSendEvent.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.c_int, ctypes.c_long, ctypes.c_void_p]
            lib.XFlush.argtypes = [ctypes.c_void_p]
            lib.XNextEvent.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
            lib.XSetErrorHandler.argtypes = [_ERROR_HANDLER]
            _lib_obj = lib
        return _lib_obj

