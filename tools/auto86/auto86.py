#!/usr/bin/env python3
"""Client for the 86Box automation Unix socket (doc/specifications/automation.md, protocol v1).
CLI: auto86.py <sock> <request...>   |   auto86.py <sock> type <text>   (US layout, set-1 scancodes)
Library: A = Auto86(sock); A.cmd("status"); A.type("format c:\\n")"""
import json, socket, sys, time

# set-1 make codes, US layout: char -> (scancode, shift)
_ROWS = [("1234567890-=", 0x02), ("qwertyuiop[]", 0x10), ("asdfghjkl;'", 0x1E), ("zxcvbnm,./", 0x2C)]
_SHIFTED = dict(zip('!@#$%^&*()_+QWERTYUIOP{}ASDFGHJKL:"ZXCVBNM<>?', '1234567890-=qwertyuiop[]asdfghjkl;\'zxcvbnm,./'))
KEYS = {c: (base + i, False) for row, base in _ROWS for i, c in enumerate(row)}
KEYS.update({'`': (0x29, False), '\\': (0x2B, False), ' ': (0x39, False), '\n': (0x1C, False), '\t': (0x0F, False)})
KEYS.update({s: (KEYS[u][0], True) for s, u in _SHIFTED.items()})
KEYS.update({'~': (0x29, True), '|': (0x2B, True)})
NAMED = {"enter": 0x1C, "esc": 0x01, "tab": 0x0F, "space": 0x39, "bksp": 0x0E, "up": 0x148, "down": 0x150,
         "left": 0x14B, "right": 0x14D, "alt": 0x38, "ctrl": 0x1D, "shift": 0x2A, "win": 0x15B, "del": 0x153,
         "pgup": 0x149, "pgdn": 0x151, "home": 0x147, "end": 0x14F,
         **{f"f{i}": 0x3A + i for i in range(1, 11)}, "f11": 0x57, "f12": 0x58}
SHIFT = 0x2A

class Auto86:
    def __init__(self, path, timeout=3600):
        self.s = socket.socket(socket.AF_UNIX); self.s.settimeout(timeout); self.s.connect(path); self.f = self.s.makefile("rb")
    def cmd(self, line, check=True):
        self.s.sendall(line.encode() + b"\n")
        r = json.loads(self.f.readline())
        if check and not r.get("ok"):
            raise RuntimeError(f"{line!r}: {r.get('error')}")
        return r
    def press(self, *names):  # chord, e.g. press("alt", "f4")
        codes = [NAMED.get(n, KEYS.get(n, (None,))[0]) for n in names]
        if None in codes:
            raise ValueError(names)
        self.cmd("key down " + " ".join(map(str, codes))); self.cmd("key up " + " ".join(map(str, reversed(codes))))
    def type(self, text):
        for ch in text:
            code, sh = KEYS[ch]
            seq = ([("down", SHIFT)] if sh else []) + [("down", code), ("up", code)] + ([("up", SHIFT)] if sh else [])
            for d, c in seq:
                self.cmd(f"key {d} {c}")
    def wait_text(self, text, ms):
        return self.cmd(f"wait text {ms} {text}").get("matched")
    def wait_serial(self, port, text, ms, frm=0):
        return self.cmd(f"wait serial {ms} {port} {frm} {text}")

def wait_socket(path, secs=30):
    for _ in range(secs * 10):
        try:
            return Auto86(path)
        except OSError:
            time.sleep(0.1)
    raise TimeoutError(path)

if __name__ == "__main__":
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    a = Auto86(sys.argv[1])
    if sys.argv[2] == "type":
        a.type(" ".join(sys.argv[3:]).encode().decode("unicode_escape")); print('{"ok":true}')
    elif sys.argv[2] == "press":
        a.press(*sys.argv[3:]); print('{"ok":true}')
    else:
        print(json.dumps(a.cmd(" ".join(sys.argv[2:]), check=False)))
