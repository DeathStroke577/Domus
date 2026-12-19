"""Domus Local Wi-Fi FastAPI & WebSocket Server."""
import asyncio
import json
import socket
import sys
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Set

from fastapi import FastAPI, HTTPException, Query, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from config import ConfigManager
from media_library import MediaLibrary
from win_control import WindowsController


def _resolve_webapp_dir() -> Path:
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS) / "webapp"
    return Path(__file__).resolve().parent.parent / "webapp"


WEBAPP_DIR = _resolve_webapp_dir()


def get_local_ips() -> List[str]:
    ips: List[str] = []
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        primary = s.getsockname()[0]
        s.close()
        if primary and not primary.startswith("127."):
            ips.append(primary)
    except Exception:
        pass
    try:
        host = socket.gethostname()
        for info in socket.getaddrinfo(host, None, socket.AF_INET):
            ip = info[4][0]
            if not ip.startswith(("127.", "169.254.")) and ip not in ips:
                ips.append(ip)
    except Exception:
        pass
    return ips or ["127.0.0.1"]


class DomusServer:
    def __init__(self, config: ConfigManager, on_event: Optional[Callable[[str, str], None]] = None) -> None:
        self.config = config
        self.on_event = on_event or (lambda evt, msg: None)
        self.win = WindowsController(
            vlc_port=config.data.get("vlc_http_port", 8089),
            vlc_password=config.data.get("vlc_http_password", "domus"),
        )
        self.library = MediaLibrary(config)
        self.clients: Set[WebSocket] = set()
        self.app = self._build_app()

    def _verify_token(self, token: Optional[str]) -> bool:
        expected = self.config.data.get("token", "")
        return bool(expected) and token == expected

    def _build_app(self) -> FastAPI:
        app = FastAPI(title="Domus Spatial PC Remote", docs_url=None, redoc_url=None)
        app.add_middleware(
            CORSMiddleware,
            allow_origins=["*"],
            allow_methods=["*"],
            allow_headers=["*"],
        )

        @app.on_event("startup")
        async def _startup() -> None:
            asyncio.get_running_loop().run_in_executor(None, self.library.scan)
            asyncio.create_task(self._telemetry_broadcaster())

        @app.get("/api/ping")
        async def ping(token: Optional[str] = Query(default=None)) -> Dict[str, Any]:
            if not self._verify_token(token):
                raise HTTPException(status_code=401, detail="Invalid pairing token")
            return {
                "ok": True,
                "device_name": self.config.data.get("device_name", "Windows Laptop"),
                "bookmarks": self.config.data.get("bookmarks", []),
            }

        @app.get("/api/library")
        async def get_library(token: Optional[str] = Query(default=None), rescan: bool = False) -> Dict[str, Any]:
            if not self._verify_token(token):
                raise HTTPException(status_code=401, detail="Invalid pairing token")
            if rescan or (not self.library.movies and not self.library.series):
                return await asyncio.get_running_loop().run_in_executor(None, self.library.scan)
            return self.library.get_catalog()

        @app.get("/api/poster/{item_id}")
        async def get_poster(item_id: str) -> FileResponse:
            p = self.library.get_poster_path(item_id)
            if not p or not p.exists():
                raise HTTPException(status_code=404, detail="Poster not found")
            return FileResponse(str(p))

        @app.get("/api/screenshot")
        async def screenshot(token: Optional[str] = Query(default=None)) -> Dict[str, Any]:
            if not self._verify_token(token):
                raise HTTPException(status_code=401, detail="Invalid pairing token")
            b64 = await asyncio.get_running_loop().run_in_executor(None, self.win.capture_screenshot_b64)
            return {"ok": bool(b64), "image": b64}

        @app.get("/api/clipboard")
        async def get_clip(token: Optional[str] = Query(default=None)) -> Dict[str, Any]:
            if not self._verify_token(token):
                raise HTTPException(status_code=401, detail="Invalid pairing token")
            text = await asyncio.get_running_loop().run_in_executor(None, self.win.get_clipboard)
            return {"ok": True, "text": text}

        @app.websocket("/ws")
        async def ws_endpoint(ws: WebSocket, token: Optional[str] = Query(default=None)) -> None:
            if not self._verify_token(token):
                await ws.close(code=4001)
                return
            await ws.accept()
            self.clients.add(ws)
            client_ip = ws.client.host if ws.client else "Phone"
            self.on_event("connect", f"Phone connected ({client_ip}) — {len(self.clients)} active")
            try:
                await ws.send_json({
                    "type": "hello",
                    "device_name": self.config.data.get("device_name", "Windows Laptop"),
                    "bookmarks": self.config.data.get("bookmarks", []),
                    "telemetry": self.win.get_telemetry(),
                })
                while True:
                    raw = await ws.receive_text()
                    msg = json.loads(raw)
                    await self._handle_ws_message(ws, msg)
            except WebSocketDisconnect:
                pass
            except Exception:
                pass
            finally:
                self.clients.discard(ws)
                self.on_event("disconnect", f"Phone disconnected ({client_ip}) — {len(self.clients)} active")

        if WEBAPP_DIR.exists():
            app.mount("/", StaticFiles(directory=str(WEBAPP_DIR), html=True), name="webapp")

        return app

    async def _handle_ws_message(self, ws: WebSocket, msg: Dict[str, Any]) -> None:
        mtype = msg.get("type", "")
        if mtype == "ping":
            await ws.send_json({"type": "pong", "ts": msg.get("ts")})
            return

        if mtype == "mouse_move":
            self.win.move_mouse(float(msg.get("dx", 0)), float(msg.get("dy", 0)))
        elif mtype == "mouse_click":
            self.win.click(msg.get("button", "left"), bool(msg.get("double", False)))
        elif mtype == "mouse_scroll":
            self.win.scroll(int(msg.get("dy", 0)), int(msg.get("dx", 0)))
        elif mtype == "mouse_drag":
            self.win.set_drag(bool(msg.get("active", False)))
        elif mtype == "key_press":
            self.win.press_key(str(msg.get("key", "")))
        elif mtype == "hotkey":
            keys = msg.get("keys", [])
            if isinstance(keys, list) and keys:
                self.win.hotkey(*[str(k) for k in keys])
        elif mtype == "type_text":
            self.win.type_text(str(msg.get("text", "")))
        elif mtype == "chrome_open":
            url = self.win.open_in_chrome(str(msg.get("query", "")))
            self.on_event("action", f"Chrome -> {url[:52]}")
        elif mtype == "chrome_action":
            act = str(msg.get("action", ""))
            self.win.chrome_action(act, msg.get("value"))
            self.on_event("action", f"Chrome: {act}")
        elif mtype == "youtube_search":
            q = str(msg.get("query", ""))
            self.win.youtube_search(q)
            self.on_event("action", f"YouTube Search -> {q[:40]}")
        elif mtype == "youtube_action":
            act = str(msg.get("action", ""))
            self.win.youtube_action(act, msg.get("value"))
            self.on_event("action", f"YouTube: {act}")
        elif mtype == "play_media":
            mid = str(msg.get("id", ""))
            item = self.library.by_id.get(mid)
            if item:
                resume = float(msg.get("resume", 0))
                res = self.win.play_local_media(item["path"], resume, mid, item.get("title", ""))
                self.on_event("action", f"Cinema Play: {item.get('title', 'Video')}")
                await ws.send_json({"type": "play_ack", **res, "item": item})
            else:
                await ws.send_json({"type": "play_ack", "ok": False, "error": "Media not found"})
        elif mtype == "vlc_action":
            act = str(msg.get("action", ""))
            res = self.win.vlc_action(act, msg.get("value"))
            self.on_event("action", f"VLC: {act}")
            await ws.send_json({"type": "vlc_ack", **res})
        elif mtype == "system_action":
            act = str(msg.get("action", ""))
            res = self.win.system_action(act, msg.get("value"))
            self.on_event("action", f"System: {act}")
            await ws.send_json({"type": "system_ack", **res})
        elif mtype == "clipboard_set":
            ok = self.win.set_clipboard(str(msg.get("text", "")))
            self.on_event("action", "Clipboard synced from phone")
            await ws.send_json({"type": "toast", "message": "Copied to Laptop Clipboard" if ok else "Clipboard failed"})

    async def _telemetry_broadcaster(self) -> None:
        while True:
            await asyncio.sleep(1.2)
            if not self.clients:
                continue
            try:
                tel = self.win.get_telemetry()
                vlc = tel.get("vlc", {})
                if vlc.get("running") and vlc.get("media_id") and vlc.get("length", 0) > 30:
                    self.config.update_progress(
                        vlc["media_id"], vlc.get("time", 0), vlc.get("length", 0), vlc.get("filename", "")
                    )
                payload = {"type": "telemetry", "data": tel}
                dead = []
                for ws in list(self.clients):
                    try:
                        await ws.send_json(payload)
                    except Exception:
                        dead.append(ws)
                for ws in dead:
                    self.clients.discard(ws)
            except Exception:
                pass
