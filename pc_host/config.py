"""Domus Persistent Configuration & Watch History Manager."""
import json
import os
import secrets
import time
from pathlib import Path
from typing import Any, Dict, List

APP_DIR = Path.home() / ".domus_remote"
CONFIG_FILE = APP_DIR / "config.json"
CACHE_DIR = APP_DIR / "poster_cache"
HISTORY_FILE = APP_DIR / "watch_history.json"


def _default_media_folders() -> List[str]:
    candidates = [
        Path.home() / "Videos",
        Path.home() / "Downloads",
    ]
    for drive in ["D:", "E:", "F:"]:
        for name in ["Movies", "TV Series", "Series", "Shows", "Videos", "Cinema"]:
            p = Path(f"{drive}/{name}")
            if p.exists() and p.is_dir():
                candidates.append(p)
    result = []
    seen = set()
    for p in candidates:
        s = str(p)
        if p.exists() and s.lower() not in seen:
            seen.add(s.lower())
            result.append(s)
    return result or [str(Path.home() / "Videos")]


DEFAULT_CONFIG: Dict[str, Any] = {
    "port": 8765,
    "token": "",
    "media_folders": [],
    "tmdb_api_key": "",
    "vlc_http_port": 8089,
    "vlc_http_password": "domus",
    "bookmarks": [
        {"name": "YouTube", "url": "https://www.youtube.com", "icon": "yt"},
        {"name": "Gmail", "url": "https://mail.google.com", "icon": "mail"},
        {"name": "Sheets", "url": "https://sheets.google.com", "icon": "sheet"},
        {"name": "GitHub", "url": "https://github.com", "icon": "code"},
        {"name": "Gemini", "url": "https://gemini.google.com", "icon": "spark"},
        {"name": "Netflix", "url": "https://www.netflix.com", "icon": "film"},
    ],
    "device_name": os.environ.get("COMPUTERNAME", "Windows Laptop"),
}


class ConfigManager:
    def __init__(self) -> None:
        APP_DIR.mkdir(parents=True, exist_ok=True)
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        self.data: Dict[str, Any] = self._load()
        self.history: Dict[str, Dict[str, Any]] = self._load_history()

    def _load(self) -> Dict[str, Any]:
        cfg = dict(DEFAULT_CONFIG)
        if CONFIG_FILE.exists():
            try:
                loaded = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
                cfg.update(loaded)
            except Exception:
                pass
        if not cfg.get("token"):
            cfg["token"] = secrets.token_urlsafe(12)
        if not cfg.get("media_folders"):
            cfg["media_folders"] = _default_media_folders()
        self._save_raw(cfg)
        return cfg

    def _save_raw(self, cfg: Dict[str, Any]) -> None:
        try:
            CONFIG_FILE.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
        except Exception:
            pass

    def save(self) -> None:
        self._save_raw(self.data)

    def regenerate_token(self) -> str:
        self.data["token"] = secrets.token_urlsafe(12)
        self.save()
        return self.data["token"]

    def add_media_folder(self, folder: str) -> bool:
        norm = str(Path(folder).resolve())
        if not Path(norm).is_dir():
            return False
        existing = {str(Path(f).resolve()).lower() for f in self.data.get("media_folders", [])}
        if norm.lower() not in existing:
            self.data.setdefault("media_folders", []).append(norm)
            self.save()
            return True
        return False

    def remove_media_folder(self, folder: str) -> bool:
        target = str(Path(folder).resolve()).lower()
        before = len(self.data.get("media_folders", []))
        self.data["media_folders"] = [
            f for f in self.data.get("media_folders", [])
            if str(Path(f).resolve()).lower() != target
        ]
        if len(self.data["media_folders"]) != before:
            self.save()
            return True
        return False

    def _load_history(self) -> Dict[str, Dict[str, Any]]:
        if HISTORY_FILE.exists():
            try:
                return json.loads(HISTORY_FILE.read_text(encoding="utf-8"))
            except Exception:
                pass
        return {}

    def save_history(self) -> None:
        try:
            HISTORY_FILE.write_text(json.dumps(self.history, indent=2), encoding="utf-8")
        except Exception:
            pass

    def update_progress(self, media_id: str, position: float, duration: float, title: str = "") -> None:
        pct = 0.0
        if duration > 0:
            pct = max(0.0, min(100.0, (position / duration) * 100.0))
        self.history[media_id] = {
            "position": round(position, 1),
            "duration": round(duration, 1),
            "percent": round(pct, 1),
            "title": title,
            "updated_at": time.time(),
        }
        self.save_history()
