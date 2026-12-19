"""Domus Isometric Spatial PC Remote — Host Launcher."""
import sys
import threading
import uvicorn

from config import ConfigManager
from gui import DomusDesktopGUI
from server import DomusServer


def start_uvicorn(app, port: int) -> None:
    config = uvicorn.Config(app, host="0.0.0.0", port=port, log_level="warning", access_log=False)
    server = uvicorn.Server(config)
    server.run()


def main() -> None:
    cfg = ConfigManager()
    domus = DomusServer(cfg)
    port = int(cfg.data.get("port", 8765))

    srv_thread = threading.Thread(target=start_uvicorn, args=(domus.app, port), daemon=True)
    srv_thread.start()

    if "--headless" in sys.argv:
        print(f"Domus headless server listening on port {port}...")
        srv_thread.join()
    else:
        gui = DomusDesktopGUI(cfg, domus)
        gui.run()


if __name__ == "__main__":
    main()
