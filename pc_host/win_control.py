"""Zero-Lag Windows 11 Native Control Engine (ctypes SendInput + Chrome/YouTube/VLC Bridge)."""
import base64
import ctypes
import io
import os
import platform
import shutil
import subprocess
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from ctypes import wintypes
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

import psutil
from PIL import ImageGrab

IS_WINDOWS = platform.system() == "Windows"

INPUT_MOUSE = 0
INPUT_KEYBOARD = 1

MOUSEEVENTF_MOVE = 0x0001
MOUSEEVENTF_LEFTDOWN = 0x0002
MOUSEEVENTF_LEFTUP = 0x0004
MOUSEEVENTF_RIGHTDOWN = 0x0008
MOUSEEVENTF_RIGHTUP = 0x0010
MOUSEEVENTF_MIDDLEDOWN = 0x0020
MOUSEEVENTF_MIDDLEUP = 0x0040
MOUSEEVENTF_WHEEL = 0x0800
MOUSEEVENTF_HWHEEL = 0x01000

KEYEVENTF_EXTENDEDKEY = 0x0001
KEYEVENTF_KEYUP = 0x0002
KEYEVENTF_UNICODE = 0x0004

VK_MAP: Dict[str, int] = {
    "backspace": 0x08, "tab": 0x09, "enter": 0x0D, "return": 0x0D,
    "shift": 0x10, "ctrl": 0x11, "control": 0x11, "alt": 0x12,
    "pause": 0x13, "capslock": 0x14, "esc": 0x1B, "escape": 0x1B,
    "space": 0x20, "pageup": 0x21, "pagedown": 0x22, "end": 0x23, "home": 0x24,
    "left": 0x25, "up": 0x26, "right": 0x27, "down": 0x28,
    "printscreen": 0x2C, "insert": 0x2D, "delete": 0x2E, "del": 0x2E,
    "win": 0x5B, "lwin": 0x5B, "rwin": 0x5C,
    "f1": 0x70, "f2": 0x71, "f3": 0x72, "f4": 0x73, "f5": 0x74, "f6": 0x75,
    "f7": 0x76, "f8": 0x77, "f9": 0x78, "f10": 0x79, "f11": 0x7A, "f12": 0x7B,
    "volume_mute": 0xAD, "volume_down": 0xAE, "volume_up": 0xAF,
    "media_next": 0xB0, "media_prev": 0xB1, "media_stop": 0xB2, "media_play_pause": 0xB3,
    "comma": 0xBC, ",": 0xBC, "period": 0xBE, ".": 0xBE, "slash": 0xBF, "/": 0xBF,
    "minus": 0xBD, "-": 0xBD, "equal": 0xBB, "=": 0xBB,
    "[": 0xDB, "]": 0xDD, ";": 0xBA, "'": 0xDE,
}
for _c in "abcdefghijklmnopqrstuvwxyz":
    VK_MAP[_c] = ord(_c.upper())
for _d in "0123456789":
    VK_MAP[_d] = ord(_d)

EXTENDED_VKS = {0x21, 0x22, 0x23, 0x24, 0x25, 0x26, 0x27, 0x28, 0x2D, 0x2E, 0x5B, 0x5C}

if IS_WINDOWS:
    ULONG_PTR = ctypes.c_uint64 if ctypes.sizeof(ctypes.c_void_p) == 8 else ctypes.c_uint32

    class MOUSEINPUT(ctypes.Structure):
        _fields_ = [
            ("dx", wintypes.LONG),
            ("dy", wintypes.LONG),
            ("mouseData", wintypes.DWORD),
            ("dwFlags", wintypes.DWORD),
            ("time", wintypes.DWORD),
            ("dwExtraInfo", ULONG_PTR),
        ]

    class KEYBDINPUT(ctypes.Structure):
        _fields_ = [
            ("wVk", wintypes.WORD),
            ("wScan", wintypes.WORD),
            ("dwFlags", wintypes.DWORD),
            ("time", wintypes.DWORD),
            ("dwExtraInfo", ULONG_PTR),
        ]

    class HARDWAREINPUT(ctypes.Structure):
        _fields_ = [
            ("uMsg", wintypes.DWORD),
            ("wParamL", wintypes.WORD),
            ("wParamH", wintypes.WORD),
        ]

    class _INPUT_UNION(ctypes.Union):
        _fields_ = [("mi", MOUSEINPUT), ("ki", KEYBDINPUT), ("hi", HARDWAREINPUT)]

    class INPUT(ctypes.Structure):
        _fields_ = [("type", wintypes.DWORD), ("union", _INPUT_UNION)]

    user32 = ctypes.windll.user32
    SendInput = user32.SendInput


class WindowsController:
    def __init__(self, vlc_port: int = 8089, vlc_password: str = "domus") -> None:
        self.vlc_port = vlc_port
        self.vlc_password = vlc_password
        self._dx_accum = 0.0
        self._dy_accum = 0.0
        self._dragging = False
        self._last_volume_est = 50
        self._current_media_id: Optional[str] = None
        self._current_media_title: str = ""

    def move_mouse(self, dx: float, dy: float) -> None:
        if not IS_WINDOWS:
            return
        self._dx_accum += dx
        self._dy_accum += dy
        ix = int(self._dx_accum)
        iy = int(self._dy_accum)
        if ix == 0 and iy == 0:
            return
        self._dx_accum -= ix
        self._dy_accum -= iy
        inp = INPUT(type=INPUT_MOUSE)
        inp.union.mi = MOUSEINPUT(dx=ix, dy=iy, mouseData=0, dwFlags=MOUSEEVENTF_MOVE, time=0, dwExtraInfo=0)
        SendInput(1, ctypes.byref(inp), ctypes.sizeof(INPUT))

    def click(self, button: str = "left", double: bool = False) -> None:
        if not IS_WINDOWS:
            return
        flags_map = {
            "left": (MOUSEEVENTF_LEFTDOWN, MOUSEEVENTF_LEFTUP),
            "right": (MOUSEEVENTF_RIGHTDOWN, MOUSEEVENTF_RIGHTUP),
            "middle": (MOUSEEVENTF_MIDDLEDOWN, MOUSEEVENTF_MIDDLEUP),
        }
        down_f, up_f = flags_map.get(button, flags_map["left"])
        count = 2 if double else 1
        for _ in range(count):
            i1 = INPUT(type=INPUT_MOUSE)
            i1.union.mi = MOUSEINPUT(0, 0, 0, down_f, 0, 0)
            i2 = INPUT(type=INPUT_MOUSE)
            i2.union.mi = MOUSEINPUT(0, 0, 0, up_f, 0, 0)
            arr = (INPUT * 2)(i1, i2)
            SendInput(2, arr, ctypes.sizeof(INPUT))
            if double:
                time.sleep(0.04)

    def set_drag(self, active: bool) -> None:
        if not IS_WINDOWS or active == self._dragging:
            return
        self._dragging = active
        flag = MOUSEEVENTF_LEFTDOWN if active else MOUSEEVENTF_LEFTUP
        inp = INPUT(type=INPUT_MOUSE)
        inp.union.mi = MOUSEINPUT(0, 0, 0, flag, 0, 0)
        SendInput(1, ctypes.byref(inp), ctypes.sizeof(INPUT))

    def scroll(self, dy: int = 0, dx: int = 0) -> None:
        if not IS_WINDOWS:
            return
        if dy:
            inp = INPUT(type=INPUT_MOUSE)
            inp.union.mi = MOUSEINPUT(0, 0, ctypes.c_uint32(int(dy)).value, MOUSEEVENTF_WHEEL, 0, 0)
            SendInput(1, ctypes.byref(inp), ctypes.sizeof(INPUT))
        if dx:
            inp = INPUT(type=INPUT_MOUSE)
            inp.union.mi = MOUSEINPUT(0, 0, ctypes.c_uint32(int(dx)).value, MOUSEEVENTF_HWHEEL, 0, 0)
            SendInput(1, ctypes.byref(inp), ctypes.sizeof(INPUT))

    def _send_vk(self, vk: int, up: bool = False) -> None:
        if not IS_WINDOWS:
            return
        flags = KEYEVENTF_KEYUP if up else 0
        if vk in EXTENDED_VKS:
            flags |= KEYEVENTF_EXTENDEDKEY
        inp = INPUT(type=INPUT_KEYBOARD)
        inp.union.ki = KEYBDINPUT(wVk=vk, wScan=0, dwFlags=flags, time=0, dwExtraInfo=0)
        SendInput(1, ctypes.byref(inp), ctypes.sizeof(INPUT))

    def press_key(self, key: str) -> None:
        vk = VK_MAP.get(key.lower())
        if vk is None:
            if len(key) == 1:
                self.type_text(key)
            return
        self._send_vk(vk, up=False)
        time.sleep(0.015)
        self._send_vk(vk, up=True)

    def hotkey(self, *keys: str) -> None:
        vks = [VK_MAP[k.lower()] for k in keys if k.lower() in VK_MAP]
        if not vks:
            return
        for vk in vks:
            self._send_vk(vk, up=False)
            time.sleep(0.012)
        for vk in reversed(vks):
            self._send_vk(vk, up=True)
            time.sleep(0.012)

    def type_text(self, text: str) -> None:
        if not IS_WINDOWS or not text:
            return
        for ch in text:
            if ch == "\n":
                self.press_key("enter")
                continue
            code = ord(ch)
            i1 = INPUT(type=INPUT_KEYBOARD)
            i1.union.ki = KEYBDINPUT(wVk=0, wScan=code, dwFlags=KEYEVENTF_UNICODE, time=0, dwExtraInfo=0)
            i2 = INPUT(type=INPUT_KEYBOARD)
            i2.union.ki = KEYBDINPUT(wVk=0, wScan=code, dwFlags=KEYEVENTF_UNICODE | KEYEVENTF_KEYUP, time=0, dwExtraInfo=0)
            arr = (INPUT * 2)(i1, i2)
            SendInput(2, arr, ctypes.sizeof(INPUT))

    def get_active_window_title(self) -> str:
        if not IS_WINDOWS:
            return "Domus Host"
        try:
            hwnd = user32.GetForegroundWindow()
            length = user32.GetWindowTextLengthW(hwnd)
            if length == 0:
                return "Desktop"
            buf = ctypes.create_unicode_buffer(length + 1)
            user32.GetWindowTextW(hwnd, buf, length + 1)
            return buf.value
        except Exception:
            return "Windows Desktop"

    def focus_window_matching(self, keyword: str) -> bool:
        if not IS_WINDOWS:
            return False
        kw = keyword.lower()
        found_hwnd = None

        @ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)
        def enum_cb(hwnd, lparam):
            nonlocal found_hwnd
            if not user32.IsWindowVisible(hwnd):
                return True
            length = user32.GetWindowTextLengthW(hwnd)
            if length <= 0:
                return True
            buf = ctypes.create_unicode_buffer(length + 1)
            user32.GetWindowTextW(hwnd, buf, length + 1)
            if kw in buf.value.lower():
                found_hwnd = hwnd
                return False
            return True

        try:
            user32.EnumWindows(enum_cb, 0)
            if found_hwnd:
                if user32.IsIconic(found_hwnd):
                    user32.ShowWindow(found_hwnd, 9)
                self._send_vk(VK_MAP["alt"], False)
                self._send_vk(VK_MAP["alt"], True)
                user32.SetForegroundWindow(found_hwnd)
                time.sleep(0.06)
                return True
        except Exception:
            pass
        return False

    def detect_active_room(self) -> Tuple[str, str]:
        title = self.get_active_window_title()
        low = title.lower()
        if "vlc" in low or "mpv" in low or "media player" in low:
            return "cinema", title
        if "youtube" in low:
            return "youtube", title
        if "chrome" in low or "edge" in low or "brave" in low or "firefox" in low:
            return "study", title
        return "utility", title

    def _find_chrome(self) -> Optional[str]:
        candidates = [
            r"C:\Program Files\Google\Chrome\Application\chrome.exe",
            r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
            str(Path(os.environ.get("LOCALAPPDATA", "")) / "Google" / "Chrome" / "Application" / "chrome.exe"),
        ]
        for c in candidates:
            if c and Path(c).exists():
                return c
        return shutil.which("chrome") or shutil.which("google-chrome")

    def open_in_chrome(self, query_or_url: str) -> str:
        raw = query_or_url.strip()
        if not raw:
            url = "https://www.google.com"
        elif raw.startswith(("http://", "https://")):
            url = raw
        elif "." in raw and " " not in raw:
            url = "https://" + raw
        else:
            url = "https://www.google.com/search?q=" + urllib.parse.quote_plus(raw)

        chrome = self._find_chrome()
        if chrome:
            subprocess.Popen([chrome, url], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        elif IS_WINDOWS:
            os.startfile(url)
        return url

    def youtube_search(self, query: str) -> str:
        q = query.strip()
        if q.startswith(("http://", "https://")) and ("youtube.com" in q or "youtu.be" in q):
            return self.open_in_chrome(q)
        url = "https://www.youtube.com/results?search_query=" + urllib.parse.quote_plus(q)
        return self.open_in_chrome(url)

    def youtube_action(self, action: str, value: Any = None) -> None:
        self.focus_window_matching("youtube")
        mapping = {
            "play_pause": lambda: self.press_key("k"),
            "rew10": lambda: self.press_key("j"),
            "fwd10": lambda: self.press_key("l"),
            "rew5": lambda: self.press_key("left"),
            "fwd5": lambda: self.press_key("right"),
            "fullscreen": lambda: self.press_key("f"),
            "theater": lambda: self.press_key("t"),
            "miniplayer": lambda: self.press_key("i"),
            "captions": lambda: self.press_key("c"),
            "mute": lambda: self.press_key("m"),
            "next": lambda: self.hotkey("shift", "n"),
            "prev": lambda: self.hotkey("shift", "p"),
            "speed_up": lambda: self.hotkey("shift", "."),
            "speed_down": lambda: self.hotkey("shift", ","),
            "vol_up": lambda: self.press_key("up"),
            "vol_down": lambda: self.press_key("down"),
            "frame_prev": lambda: self.press_key(","),
            "frame_next": lambda: self.press_key("."),
            "jump_pct": lambda: self.press_key(str(max(0, min(9, int(value or 0))))),
        }
        fn = mapping.get(action)
        if fn:
            fn()

    def chrome_action(self, action: str, value: Any = None) -> None:
        self.focus_window_matching("chrome")
        mapping = {
            "new_tab": lambda: self.hotkey("ctrl", "t"),
            "close_tab": lambda: self.hotkey("ctrl", "w"),
            "reopen_tab": lambda: self.hotkey("ctrl", "shift", "t"),
            "next_tab": lambda: self.hotkey("ctrl", "tab"),
            "prev_tab": lambda: self.hotkey("ctrl", "shift", "tab"),
            "back": lambda: self.hotkey("alt", "left"),
            "forward": lambda: self.hotkey("alt", "right"),
            "refresh": lambda: self.hotkey("ctrl", "r"),
            "address_bar": lambda: self.hotkey("ctrl", "l"),
            "find": lambda: self.hotkey("ctrl", "f"),
            "zoom_in": lambda: self.hotkey("ctrl", "="),
            "zoom_out": lambda: self.hotkey("ctrl", "-"),
            "zoom_reset": lambda: self.hotkey("ctrl", "0"),
            "fullscreen": lambda: self.press_key("f11"),
            "incognito": lambda: self.hotkey("ctrl", "shift", "n"),
            "downloads": lambda: self.hotkey("ctrl", "j"),
            "history": lambda: self.hotkey("ctrl", "h"),
            "tab_index": lambda: self.hotkey("ctrl", str(max(1, min(9, int(value or 1))))),
        }
        fn = mapping.get(action)
        if fn:
            fn()

    def _find_vlc(self) -> Optional[str]:
        candidates = [
            r"C:\Program Files\VideoLAN\VLC\vlc.exe",
            r"C:\Program Files (x86)\VideoLAN\VLC\vlc.exe",
        ]
        for c in candidates:
            if Path(c).exists():
                return c
        return shutil.which("vlc")

    def play_local_media(self, filepath: str, start_seconds: float = 0.0, media_id: str = "", title: str = "") -> Dict[str, Any]:
        p = Path(filepath)
        if not p.exists():
            return {"ok": False, "error": "File not found on PC"}
        self._current_media_id = media_id
        self._current_media_title = title or p.stem
        vlc = self._find_vlc()
        if vlc:
            cmd = [
                vlc,
                str(p),
                "--fullscreen",
                "--no-video-title-show",
                "--one-instance",
                "--extraintf", "http",
                "--http-host", "127.0.0.1",
                "--http-port", str(self.vlc_port),
                "--http-password", self.vlc_password,
            ]
            if start_seconds > 5:
                cmd.extend(["--start-time", str(int(start_seconds))])
            subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return {"ok": True, "player": "vlc", "title": self._current_media_title}
        elif IS_WINDOWS:
            os.startfile(str(p))
            return {"ok": True, "player": "default", "title": self._current_media_title}
        return {"ok": True, "player": "simulated", "title": self._current_media_title}

    def _vlc_http(self, command: str = "") -> Optional[Dict[str, Any]]:
        url = f"http://127.0.0.1:{self.vlc_port}/requests/status.xml"
        if command:
            url += f"?{command}"
        req = urllib.request.Request(url)
        auth = base64.b64encode(f":{self.vlc_password}".encode()).decode()
        req.add_header("Authorization", f"Basic {auth}")
        try:
            with urllib.request.urlopen(req, timeout=0.45) as resp:
                xml_data = resp.read()
            root = ET.fromstring(xml_data)
            state = root.findtext("state", "stopped")
            length = float(root.findtext("length", "0") or 0)
            pos_time = float(root.findtext("time", "0") or 0)
            vol = int(root.findtext("volume", "256") or 256)
            fullscreen = root.findtext("fullscreen", "0") in ("1", "true")
            filename = ""
            for info in root.findall(".//info"):
                if info.attrib.get("name") == "filename":
                    filename = info.text or ""
                    break
            return {
                "running": True,
                "state": state,
                "time": pos_time,
                "length": length,
                "volume": min(100, int((vol / 256.0) * 100)),
                "fullscreen": fullscreen,
                "filename": filename or self._current_media_title,
                "media_id": self._current_media_id,
            }
        except Exception:
            return None

    def get_vlc_status(self) -> Dict[str, Any]:
        st = self._vlc_http()
        if st:
            return st
        return {"running": False, "state": "stopped", "time": 0, "length": 0, "volume": 100, "filename": ""}

    def vlc_action(self, action: str, value: Any = None) -> Dict[str, Any]:
        http_map = {
            "play_pause": "command=pl_pause",
            "stop": "command=pl_stop",
            "fullscreen": "command=fullscreen",
            "rew10": "command=seek&val=-10",
            "fwd10": "command=seek&val=+10",
            "rew60": "command=seek&val=-60",
            "fwd60": "command=seek&val=+60",
            "seek": f"command=seek&val={int(value or 0)}",
            "volume": f"command=volume&val={int((max(0, min(100, int(value or 50))) / 100.0) * 256)}",
        }
        if action in http_map:
            res = self._vlc_http(http_map[action])
            if res:
                return {"ok": True, "status": res}

        self.focus_window_matching("vlc")
        key_map = {
            "play_pause": lambda: self.press_key("space"),
            "fullscreen": lambda: self.press_key("f"),
            "rew10": lambda: self.hotkey("alt", "left"),
            "fwd10": lambda: self.hotkey("alt", "right"),
            "rew60": lambda: self.hotkey("ctrl", "left"),
            "fwd60": lambda: self.hotkey("ctrl", "right"),
            "subtitle": lambda: self.press_key("v"),
            "audio_track": lambda: self.press_key("b"),
            "mute": lambda: self.press_key("m"),
            "quit": lambda: self.hotkey("ctrl", "q"),
            "stop": lambda: self.press_key("s"),
        }
        fn = key_map.get(action)
        if fn:
            fn()
            return {"ok": True}
        return {"ok": False}

    def system_action(self, action: str, value: Any = None) -> Dict[str, Any]:
        if action == "vol_up":
            self.press_key("volume_up")
            self._last_volume_est = min(100, self._last_volume_est + 4)
        elif action == "vol_down":
            self.press_key("volume_down")
            self._last_volume_est = max(0, self._last_volume_est - 4)
        elif action == "vol_mute":
            self.press_key("volume_mute")
        elif action == "set_volume" and value is not None:
            level = max(0, min(100, int(value)))
            self._set_windows_volume(level)
            self._last_volume_est = level
        elif action == "set_brightness" and value is not None:
            level = max(5, min(100, int(value)))
            self._set_windows_brightness(level)
        elif action == "media_play_pause":
            self.press_key("media_play_pause")
        elif action == "media_next":
            self.press_key("media_next")
        elif action == "media_prev":
            self.press_key("media_prev")
        elif action == "show_desktop":
            self.hotkey("win", "d")
        elif action == "task_view":
            self.hotkey("win", "tab")
        elif action == "alt_tab":
            self.hotkey("alt", "tab")
        elif action == "close_window":
            self.hotkey("alt", "f4")
        elif action == "lock":
            if IS_WINDOWS:
                user32.LockWorkStation()
        elif action == "sleep":
            if IS_WINDOWS:
                subprocess.Popen(["rundll32.exe", "powrprof.dll,SetSuspendState", "0,1,0"])
        return {"ok": True, "volume": self._last_volume_est}

    def _set_windows_volume(self, level: int) -> None:
        if not IS_WINDOWS:
            return
        ps = (
            "$obj = New-Object -ComObject WScript.Shell; "
            "for($i=0;$i -lt 50;$i++){$obj.SendKeys([char]174)}; "
            f"for($i=0;$i -lt {int(level/2)};$i++){{$obj.SendKeys([char]175)}}"
        )
        subprocess.Popen(
            ["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-Command", ps],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
        )

    def _set_windows_brightness(self, level: int) -> None:
        if not IS_WINDOWS:
            return
        ps = f"(Get-WmiObject -Namespace root/WMI -Class WmiMonitorBrightnessMethods).WmiSetBrightness(1,{int(level)})"
        subprocess.Popen(
            ["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-Command", ps],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
        )

    def set_clipboard(self, text: str) -> bool:
        if not IS_WINDOWS:
            return False
        try:
            p = subprocess.Popen(["clip"], stdin=subprocess.PIPE)
            p.communicate(text.encode("utf-16-le"))
            return True
        except Exception:
            return False

    def get_clipboard(self) -> str:
        if not IS_WINDOWS:
            return ""
        try:
            out = subprocess.check_output(
                ["powershell", "-NoProfile", "-Command", "Get-Clipboard"],
                timeout=1.5
            )
            return out.decode("utf-8", errors="ignore").strip()
        except Exception:
            return ""

    def capture_screenshot_b64(self, max_width: int = 960) -> Optional[str]:
        try:
            img = ImageGrab.grab()
            if img.width > max_width:
                ratio = max_width / float(img.width)
                img = img.resize((max_width, int(img.height * ratio)))
            buf = io.BytesIO()
            img.convert("RGB").save(buf, format="JPEG", quality=68, optimize=True)
            return base64.b64encode(buf.getvalue()).decode("ascii")
        except Exception:
            return None

    def get_telemetry(self) -> Dict[str, Any]:
        room, title = self.detect_active_room()
        bat = psutil.sensors_battery()
        vlc = self.get_vlc_status()
        if vlc.get("running") and vlc.get("state") in ("playing", "paused"):
            room = "cinema"
        return {
            "cpu": round(psutil.cpu_percent(interval=None), 1),
            "ram": round(psutil.virtual_memory().percent, 1),
            "battery": round(bat.percent) if bat else 100,
            "charging": bool(bat.power_plugged) if bat else True,
            "active_room": room,
            "active_window": title[:64],
            "vlc": vlc,
            "volume": self._last_volume_est,
        }
