"""The screen of the machine OpenDuet runs on, for the computer tools.

Windows only. It reads one JSON step on stdin and answers on stdout: a
screenshot as PNG bytes, every other step as JSON. Nothing beyond the Python
standard library is used (ctypes and zlib), so it runs from an embeddable
Python with no packages and needs no install.

Screenshots come back in the tools' frame (`frame`, 1280x720 by default),
stretched from the whole virtual screen, and positions in that frame are mapped
back to the real screen, so the service never scales anything.

Exit 0 with the answer, 2 when the step is refused (the message on stderr),
and 1 when it failed.
"""
import ctypes
import json
import os
import re
import struct
import sys
import time
import zlib

if os.name != "nt":
    sys.stderr.write("this desktop helper runs on Windows only\n")
    sys.exit(2)

from ctypes import wintypes  # noqa: E402

user32 = ctypes.WinDLL("user32", use_last_error=True)
gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)

try:
    # Real pixels, not the scaled ones a DPI-unaware process is told about.
    ctypes.WinDLL("shcore").SetProcessDpiAwareness(2)
except Exception:  # noqa: BLE001
    try:
        user32.SetProcessDPIAware()
    except Exception:  # noqa: BLE001
        pass

SM_XVIRTUALSCREEN, SM_YVIRTUALSCREEN, SM_CXVIRTUALSCREEN, SM_CYVIRTUALSCREEN = 76, 77, 78, 79
SRCCOPY, CAPTUREBLT, HALFTONE, DIB_RGB_COLORS = 0x00CC0020, 0x40000000, 4, 0

INPUT_MOUSE, INPUT_KEYBOARD = 0, 1
MOUSEEVENTF_MOVE, MOUSEEVENTF_ABSOLUTE, MOUSEEVENTF_VIRTUALDESK = 0x0001, 0x8000, 0x4000
MOUSEEVENTF_LEFTDOWN, MOUSEEVENTF_LEFTUP = 0x0002, 0x0004
MOUSEEVENTF_RIGHTDOWN, MOUSEEVENTF_RIGHTUP = 0x0008, 0x0010
MOUSEEVENTF_MIDDLEDOWN, MOUSEEVENTF_MIDDLEUP = 0x0020, 0x0040
MOUSEEVENTF_WHEEL = 0x0800
KEYEVENTF_EXTENDEDKEY, KEYEVENTF_KEYUP, KEYEVENTF_UNICODE = 0x0001, 0x0002, 0x0004
WHEEL_DELTA = 120

ULONG_PTR = ctypes.c_size_t


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [("dx", wintypes.LONG), ("dy", wintypes.LONG), ("mouseData", wintypes.DWORD),
                ("dwFlags", wintypes.DWORD), ("time", wintypes.DWORD), ("dwExtraInfo", ULONG_PTR)]


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [("wVk", wintypes.WORD), ("wScan", wintypes.WORD), ("dwFlags", wintypes.DWORD),
                ("time", wintypes.DWORD), ("dwExtraInfo", ULONG_PTR)]


class HARDWAREINPUT(ctypes.Structure):
    _fields_ = [("uMsg", wintypes.DWORD), ("wParamL", wintypes.WORD), ("wParamH", wintypes.WORD)]


class _INPUTUNION(ctypes.Union):
    _fields_ = [("mi", MOUSEINPUT), ("ki", KEYBDINPUT), ("hi", HARDWAREINPUT)]


class INPUT(ctypes.Structure):
    _fields_ = [("type", wintypes.DWORD), ("u", _INPUTUNION)]


class BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [("biSize", wintypes.DWORD), ("biWidth", wintypes.LONG), ("biHeight", wintypes.LONG),
                ("biPlanes", wintypes.WORD), ("biBitCount", wintypes.WORD),
                ("biCompression", wintypes.DWORD), ("biSizeImage", wintypes.DWORD),
                ("biXPelsPerMeter", wintypes.LONG), ("biYPelsPerMeter", wintypes.LONG),
                ("biClrUsed", wintypes.DWORD), ("biClrImportant", wintypes.DWORD)]


user32.SendInput.argtypes = [wintypes.UINT, ctypes.POINTER(INPUT), ctypes.c_int]
user32.GetDC.restype = wintypes.HDC
gdi32.CreateCompatibleDC.restype = wintypes.HDC
gdi32.CreateCompatibleBitmap.restype = wintypes.HBITMAP
gdi32.SelectObject.restype = wintypes.HGDIOBJ
user32.GetForegroundWindow.restype = wintypes.HWND


def refuse(message):
    sys.stderr.write(message + "\n")
    sys.exit(2)


def fail(message):
    sys.stderr.write(message + "\n")
    sys.exit(1)


def virtual_screen():
    metric = user32.GetSystemMetrics
    return (metric(SM_XVIRTUALSCREEN), metric(SM_YVIRTUALSCREEN),
            metric(SM_CXVIRTUALSCREEN), metric(SM_CYVIRTUALSCREEN))


def number(value, low, high, name):
    if not isinstance(value, (int, float)) or value != value:
        refuse(f"{name} must be a number")
    if value < low or value > high:
        refuse(f"{name} must be from {low} to {high}")
    return int(value)


def png(width, height, bgra):
    rows = bytearray()
    stride = width * 4
    for y in range(height):
        rows.append(0)
        row = bgra[y * stride:(y + 1) * stride]
        # BGRA to RGB.
        rgb = bytearray(width * 3)
        rgb[0::3] = row[2::4]
        rgb[1::3] = row[1::4]
        rgb[2::3] = row[0::4]
        rows += rgb

    def chunk(kind, data):
        body = kind + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF)

    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header)
            + chunk(b"IDAT", zlib.compress(bytes(rows), 6)) + chunk(b"IEND", b""))


def screenshot(frame):
    width, height = frame
    left, top, real_w, real_h = virtual_screen()
    screen = user32.GetDC(None)
    memory = gdi32.CreateCompatibleDC(screen)
    bitmap = gdi32.CreateCompatibleBitmap(screen, width, height)
    try:
        gdi32.SelectObject(memory, bitmap)
        gdi32.SetStretchBltMode(memory, HALFTONE)
        gdi32.SetBrushOrgEx(memory, 0, 0, None)
        if not gdi32.StretchBlt(memory, 0, 0, width, height, screen, left, top, real_w, real_h,
                                SRCCOPY | CAPTUREBLT):
            fail("the screen could not be copied (is the session locked?)")
        info = BITMAPINFOHEADER()
        info.biSize = ctypes.sizeof(BITMAPINFOHEADER)
        info.biWidth, info.biHeight = width, -height  # top-down rows
        info.biPlanes, info.biBitCount = 1, 32
        buffer = ctypes.create_string_buffer(width * height * 4)
        if not gdi32.GetDIBits(memory, bitmap, 0, height, buffer, ctypes.byref(info), DIB_RGB_COLORS):
            fail("the screen could not be read")
        sys.stdout.buffer.write(png(width, height, buffer.raw))
    finally:
        gdi32.DeleteObject(bitmap)
        gdi32.DeleteDC(memory)
        user32.ReleaseDC(None, screen)


def send(*inputs):
    array = (INPUT * len(inputs))(*inputs)
    if user32.SendInput(len(inputs), array, ctypes.sizeof(INPUT)) != len(inputs):
        fail("Windows refused the input (a window of another user or an admin app may be in front)")


def mouse(flags, dx=0, dy=0, data=0):
    item = INPUT(type=INPUT_MOUSE)
    item.u.mi = MOUSEINPUT(dx, dy, data & 0xFFFFFFFF, flags, 0, 0)
    return item


def move_to(frame, x, y):
    width, height = frame
    x = number(x, 0, width - 1, "x")
    y = number(y, 0, height - 1, "y")
    # Normalised 0..65535 over the virtual screen.
    nx = int((x + 0.5) * 65535 / width)
    ny = int((y + 0.5) * 65535 / height)
    send(mouse(MOUSEEVENTF_MOVE | MOUSEEVENTF_ABSOLUTE | MOUSEEVENTF_VIRTUALDESK, nx, ny))
    time.sleep(0.03)


def click(frame, step):
    move_to(frame, step.get("x"), step.get("y"))
    button = step.get("button", 1)
    count = number(step.get("count", 1), 1, 3, "count")
    down, up = {1: (MOUSEEVENTF_LEFTDOWN, MOUSEEVENTF_LEFTUP),
                2: (MOUSEEVENTF_MIDDLEDOWN, MOUSEEVENTF_MIDDLEUP),
                3: (MOUSEEVENTF_RIGHTDOWN, MOUSEEVENTF_RIGHTUP)}.get(button, (None, None))
    if down is None:
        refuse("button is 1, 2 or 3")
    for _ in range(count):
        send(mouse(down), mouse(up))
        time.sleep(0.08)
    return {"clicked": [step["x"], step["y"]], "window": active_window()}


def type_text(text):
    if not isinstance(text, str) or len(text) > 10000:
        refuse("text is at most 10000 characters")
    for char in text.replace("\r\n", "\n"):
        if char == "\n":
            press_combo(["Return"])
            continue
        for unit in struct.unpack(f"<{len(char.encode('utf-16-le')) // 2}H", char.encode("utf-16-le")):
            down = INPUT(type=INPUT_KEYBOARD)
            down.u.ki = KEYBDINPUT(0, unit, KEYEVENTF_UNICODE, 0, 0)
            up = INPUT(type=INPUT_KEYBOARD)
            up.u.ki = KEYBDINPUT(0, unit, KEYEVENTF_UNICODE | KEYEVENTF_KEYUP, 0, 0)
            send(down, up)
        time.sleep(0.008)
    return {"typed": len(text), "window": active_window()}


# X keysym names, as the tools speak them, to Windows virtual keys.
VK = {
    "return": 0x0D, "enter": 0x0D, "kp_enter": 0x0D, "tab": 0x09, "escape": 0x1B, "esc": 0x1B,
    "backspace": 0x08, "delete": 0x2E, "insert": 0x2D, "home": 0x24, "end": 0x23,
    "prior": 0x21, "page_up": 0x21, "pageup": 0x21, "next": 0x22, "page_down": 0x22,
    "pagedown": 0x22, "left": 0x25, "up": 0x26, "right": 0x27, "down": 0x28,
    "space": 0x20, "menu": 0x5D, "caps_lock": 0x14, "print": 0x2C,
    "ctrl": 0x11, "control": 0x11, "control_l": 0x11, "control_r": 0x11,
    "shift": 0x10, "shift_l": 0x10, "shift_r": 0x10,
    "alt": 0x12, "alt_l": 0x12, "alt_r": 0x12,
    "super": 0x5B, "super_l": 0x5B, "meta": 0x5B, "win": 0x5B, "cmd": 0x5B,
    "minus": 0xBD, "equal": 0xBB, "plus": 0xBB, "comma": 0xBC, "period": 0xBE,
    "slash": 0xBF, "semicolon": 0xBA, "apostrophe": 0xDE, "bracketleft": 0xDB,
    "bracketright": 0xDD, "backslash": 0xDC, "grave": 0xC0,
}
for n in range(1, 25):
    VK[f"f{n}"] = 0x6F + n
EXTENDED = {0x2E, 0x2D, 0x24, 0x23, 0x21, 0x22, 0x25, 0x26, 0x27, 0x28, 0x5B, 0x5D}


def vk_of(name):
    low = name.lower()
    if low in VK:
        return VK[low]
    if len(name) == 1 and name.isalnum():
        return ord(name.upper())
    refuse(f"not a key name: {name!r}")


def key_input(vk, up):
    item = INPUT(type=INPUT_KEYBOARD)
    flags = (KEYEVENTF_KEYUP if up else 0) | (KEYEVENTF_EXTENDEDKEY if vk in EXTENDED else 0)
    item.u.ki = KEYBDINPUT(vk, 0, flags, 0, 0)
    return item


def press_combo(parts):
    codes = [vk_of(part) for part in parts]
    send(*[key_input(code, False) for code in codes], *[key_input(code, True) for code in reversed(codes)])
    time.sleep(0.04)


def keys(names):
    if not isinstance(names, list) or not names or len(names) > 50:
        refuse("keys is a list of 1 to 50 key names")
    for name in names:
        if not isinstance(name, str) or not re.match(r"^[A-Za-z0-9_+]{1,48}$", name):
            refuse(f"not a key name: {name!r}")
        press_combo(name.split("+"))
    return {"pressed": names, "window": active_window()}


def scroll(frame, step):
    move_to(frame, step.get("x"), step.get("y"))
    steps = number(step.get("dy", 0), -50, 50, "dy")
    # Positive is down, as in X; Windows counts up as positive.
    send(mouse(MOUSEEVENTF_WHEEL, data=-steps * WHEEL_DELTA))
    return {"scrolled": steps, "window": active_window()}


def active_window():
    window = user32.GetForegroundWindow()
    if not window:
        return ""
    length = user32.GetWindowTextLengthW(window)
    title = ctypes.create_unicode_buffer(length + 1)
    user32.GetWindowTextW(window, title, length + 1)
    return title.value


def open_url(url):
    if not isinstance(url, str) or not re.match(r"^https?://[^\s]{1,2000}$", url):
        refuse("only an http or https address can be opened")
    os.startfile(url)  # the person's default browser
    time.sleep(1.5)
    return {"opened": url, "window": active_window()}


def main():
    try:
        step = json.loads(sys.stdin.read() or "{}")
    except ValueError:
        refuse("the step is not JSON")
    frame_given = step.get("frame") or {}
    frame = (number(frame_given.get("width", 1280), 64, 7680, "frame width"),
             number(frame_given.get("height", 720), 64, 4320, "frame height"))
    kind = step.get("kind")
    if kind == "screenshot":
        screenshot(frame)
        return
    if kind == "info":
        _, _, width, height = virtual_screen()
        answer = {"width": frame[0], "height": frame[1], "screen": [width, height],
                  "window": active_window(), "browser": False}
    elif kind == "click":
        answer = click(frame, step)
    elif kind == "type":
        answer = type_text(step.get("text"))
    elif kind == "key":
        answer = keys(step.get("keys"))
    elif kind == "scroll":
        answer = scroll(frame, step)
    elif kind == "open":
        answer = open_url(step.get("url"))
    else:
        refuse(f"this computer does not take a {kind!r} step")
    sys.stdout.write(json.dumps(answer))


if __name__ == "__main__":
    main()
