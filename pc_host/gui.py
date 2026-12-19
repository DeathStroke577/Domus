"""Domus PC Companion — Sleek Architectural Dark-Glass QR Pairing Desktop App."""
import datetime
import threading
import tkinter as tk
from tkinter import filedialog, ttk
from typing import List, Optional

import qrcode
from PIL import Image, ImageTk

from config import ConfigManager
from server import DomusServer, get_local_ips

BG = "#0B0E14"
SURFACE = "#131822"
SURFACE_2 = "#1B2230"
BORDER = "#273142"
TEXT = "#F4F1EA"
MUTED = "#8E99AD"
ACCENT = "#E89B54"
TEAL = "#4ED4B8"


class DomusDesktopGUI:
    def __init__(self, config: ConfigManager, server: DomusServer) -> None:
        self.config = config
        self.server = server
        self.ips: List[str] = get_local_ips()
        self.selected_ip = self.ips[0]
        self.qr_photo: Optional[ImageTk.PhotoImage] = None

        self.root = tk.Tk()
        self.root.title("DOMUS — Isometric Spatial PC Host")
        self.root.geometry("880x600")
        self.root.minsize(820, 560)
        self.root.configure(bg=BG)

        self._style_ttk()
        self._build_ui()
        self._render_qr()
        self.server.on_event = self._on_server_event

    def _style_ttk(self) -> None:
        style = ttk.Style(self.root)
        try:
            style.theme_use("clam")
        except Exception:
            pass
        style.configure("TCombobox", fieldbackground=SURFACE_2, background=SURFACE_2, foreground=TEXT, bordercolor=BORDER)

    def _build_ui(self) -> None:
        header = tk.Frame(self.root, bg=BG, padx=28, pady=18)
        header.pack(fill="x")

        title_col = tk.Frame(header, bg=BG)
        title_col.pack(side="left")
        tk.Label(title_col, text="DOMUS", fg=TEXT, bg=BG, font=("Segoe UI Semibold", 20)).pack(anchor="w")
        tk.Label(
            title_col, text="ISOMETRIC SPATIAL PC HOST  ·  SAME WI-FI ZERO-LATENCY BRIDGE",
            fg=MUTED, bg=BG, font=("Consolas", 9)
        ).pack(anchor="w", pady=(2, 0))

        status_wrap = tk.Frame(header, bg=SURFACE, highlightbackground=BORDER, highlightthickness=1, padx=14, pady=8)
        status_wrap.pack(side="right")
        self.status_dot = tk.Label(status_wrap, text="●", fg=TEAL, bg=SURFACE, font=("Segoe UI", 11))
        self.status_dot.pack(side="left", padx=(0, 6))
        self.status_lbl = tk.Label(
            status_wrap, text="Wi-Fi Server Online · Ready to Pair", fg=TEXT, bg=SURFACE, font=("Segoe UI", 9, "bold")
        )
        self.status_lbl.pack(side="left")

        body = tk.Frame(self.root, bg=BG, padx=28, pady=4)
        body.pack(fill="both", expand=True)

        # LEFT CARD: QR Pairing Stage
        left = tk.Frame(body, bg=SURFACE, highlightbackground=BORDER, highlightthickness=1, padx=22, pady=20)
        left.pack(side="left", fill="y", padx=(0, 16))

        tk.Label(left, text="SCAN WITH PHONE CAMERA", fg=ACCENT, bg=SURFACE, font=("Consolas", 9, "bold")).pack(anchor="w")
        tk.Label(
            left, text="Connect phone & laptop to the same Wi-Fi", fg=MUTED, bg=SURFACE, font=("Segoe UI", 9)
        ).pack(anchor="w", pady=(2, 14))

        qr_holder = tk.Frame(left, bg="#F8F6F0", padx=12, pady=12)
        qr_holder.pack()
        self.qr_label = tk.Label(qr_holder, bg="#F8F6F0")
        self.qr_label.pack()

        self.url_var = tk.StringVar()
        url_box = tk.Entry(
            left, textvariable=self.url_var, readonlybackground=SURFACE_2, fg=TEXT,
            font=("Consolas", 9), relief="flat", state="readonly", justify="center", width=34
        )
        url_box.pack(pady=(14, 10), ipady=7)

        ip_row = tk.Frame(left, bg=SURFACE)
        ip_row.pack(fill="x", pady=(2, 0))
        tk.Label(ip_row, text="Wi-Fi IP:", fg=MUTED, bg=SURFACE, font=("Segoe UI", 9)).pack(side="left")
        self.ip_combo = ttk.Combobox(ip_row, values=self.ips, state="readonly", width=15)
        self.ip_combo.set(self.selected_ip)
        self.ip_combo.bind("<<ComboboxSelected>>", self._on_ip_change)
        self.ip_combo.pack(side="left", padx=(8, 8))

        tk.Button(
            ip_row, text="New PIN", command=self._regen_token,
            bg=SURFACE_2, fg=TEXT, activebackground=BORDER, activeforeground=TEXT,
            relief="flat", padx=10, pady=4, font=("Segoe UI", 8, "bold"), cursor="hand2"
        ).pack(side="right")

        # RIGHT COLUMN
        right = tk.Frame(body, bg=BG)
        right.pack(side="right", fill="both", expand=True)

        vault = tk.Frame(right, bg=SURFACE, highlightbackground=BORDER, highlightthickness=1, padx=18, pady=16)
        vault.pack(fill="x", pady=(0, 14))

        v_head = tk.Frame(vault, bg=SURFACE)
        v_head.pack(fill="x")
        tk.Label(v_head, text="PRIVATE CINEMA FOLDERS", fg=ACCENT, bg=SURFACE, font=("Consolas", 9, "bold")).pack(side="left")
        self.lib_count_lbl = tk.Label(v_head, text="Scanning...", fg=TEAL, bg=SURFACE, font=("Consolas", 9))
        self.lib_count_lbl.pack(side="right")

        self.folder_list = tk.Listbox(
            vault, bg=SURFACE_2, fg=TEXT, selectbackground=ACCENT, selectforeground="#0B0E14",
            relief="flat", height=4, font=("Consolas", 9), highlightthickness=0
        )
        self.folder_list.pack(fill="x", pady=(10, 10))
        self._refresh_folder_list()

        v_btns = tk.Frame(vault, bg=SURFACE)
        v_btns.pack(fill="x")
        self._btn(v_btns, "+ Add Folder", self._add_folder, accent=True).pack(side="left", padx=(0, 8))
        self._btn(v_btns, "Remove", self._remove_folder).pack(side="left", padx=(0, 8))
        self._btn(v_btns, "Rescan Library", self._rescan_library).pack(side="right")

        tmdb_card = tk.Frame(right, bg=SURFACE, highlightbackground=BORDER, highlightthickness=1, padx=18, pady=14)
        tmdb_card.pack(fill="x", pady=(0, 14))
        tk.Label(
            tmdb_card, text="OFFICIAL HD POSTERS (OPTIONAL TMDB API KEY)",
            fg=ACCENT, bg=SURFACE, font=("Consolas", 9, "bold")
        ).pack(anchor="w")
        t_row = tk.Frame(tmdb_card, bg=SURFACE)
        t_row.pack(fill="x", pady=(8, 0))
        self.tmdb_var = tk.StringVar(value=self.config.data.get("tmdb_api_key", ""))
        tk.Entry(
            t_row, textvariable=self.tmdb_var, bg=SURFACE_2, fg=TEXT, insertbackground=TEXT,
            relief="flat", font=("Consolas", 9)
        ).pack(side="left", fill="x", expand=True, ipady=6, padx=(0, 8))
        self._btn(t_row, "Save & Fetch", self._save_tmdb).pack(side="right")

        log_card = tk.Frame(right, bg=SURFACE, highlightbackground=BORDER, highlightthickness=1, padx=18, pady=14)
        log_card.pack(fill="both", expand=True)
        tk.Label(log_card, text="LIVE CONNECTION FEED", fg=MUTED, bg=SURFACE, font=("Consolas", 9, "bold")).pack(anchor="w")
        self.log_text = tk.Text(
            log_card, bg=SURFACE_2, fg="#C8D3E5", relief="flat", height=6,
            font=("Consolas", 8), state="disabled", highlightthickness=0, padx=8, pady=6
        )
        self.log_text.pack(fill="both", expand=True, pady=(8, 0))

        self._append_log("Domus Host initialized. Scan the QR code with your phone.")
        self.root.after(1800, self._update_library_counts)

    def _btn(self, parent, text, cmd, accent=False) -> tk.Button:
        return tk.Button(
            parent, text=text, command=cmd,
            bg=ACCENT if accent else SURFACE_2,
            fg="#0B0E14" if accent else TEXT,
            activebackground=BORDER, activeforeground=TEXT,
            relief="flat", padx=12, pady=5, font=("Segoe UI", 8, "bold"), cursor="hand2"
        )

    def _pair_url(self) -> str:
        port = self.config.data.get("port", 8765)
        token = self.config.data.get("token", "")
        return f"http://{self.selected_ip}:{port}/?token={token}"

    def _render_qr(self) -> None:
        url = self._pair_url()
        self.url_var.set(f"http://{self.selected_ip}:{self.config.data.get('port', 8765)}")
        qr = qrcode.QRCode(version=None, error_correction=qrcode.constants.ERROR_CORRECT_M, box_size=7, border=1)
        qr.add_data(url)
        qr.make(fit=True)
        img = qr.make_image(fill_color="#0B0E14", back_color="#F8F6F0").convert("RGB")
        img = img.resize((230, 230), Image.NEAREST)
        self.qr_photo = ImageTk.PhotoImage(img)
        self.qr_label.configure(image=self.qr_photo)

    def _on_ip_change(self, _evt=None) -> None:
        self.selected_ip = self.ip_combo.get()
        self._render_qr()
        self._append_log(f"Switched QR Wi-Fi interface -> {self.selected_ip}")

    def _regen_token(self) -> None:
        self.config.regenerate_token()
        self._render_qr()
        self._append_log("Generated a fresh pairing token. Re-scan QR on phone.")

    def _refresh_folder_list(self) -> None:
        self.folder_list.delete(0, tk.END)
        for f in self.config.data.get("media_folders", []):
            self.folder_list.insert(tk.END, f)

    def _add_folder(self) -> None:
        folder = filedialog.askdirectory(title="Select Movies or TV Series Folder")
        if folder and self.config.add_media_folder(folder):
            self._refresh_folder_list()
            self._append_log(f"Added media folder: {folder}")
            self._rescan_library()

    def _remove_folder(self) -> None:
        sel = self.folder_list.curselection()
        if not sel:
            return
        folder = self.folder_list.get(sel[0])
        self.config.remove_media_folder(folder)
        self._refresh_folder_list()
        self._append_log(f"Removed media folder: {folder}")
        self._rescan_library()

    def _rescan_library(self) -> None:
        self.lib_count_lbl.configure(text="Scanning...")
        def _work():
            self.server.library.scan()
            self.root.after(0, self._update_library_counts)
        threading.Thread(target=_work, daemon=True).start()

    def _update_library_counts(self) -> None:
        m = len(self.server.library.movies)
        s = len(self.server.library.series)
        self.lib_count_lbl.configure(text=f"{m} Movies · {s} Series")

    def _save_tmdb(self) -> None:
        self.config.data["tmdb_api_key"] = self.tmdb_var.get().strip()
        self.config.save()
        self._append_log("TMDB key saved. Fetching official movie/series posters...")
        self._rescan_library()

    def _on_server_event(self, evt: str, message: str) -> None:
        self.root.after(0, lambda: self._handle_event_ui(evt, message))

    def _handle_event_ui(self, evt: str, message: str) -> None:
        if evt == "connect":
            self.status_dot.configure(fg=TEAL)
            self.status_lbl.configure(text=f"Phone Paired · {len(self.server.clients)} Connected")
        elif evt == "disconnect":
            if not self.server.clients:
                self.status_dot.configure(fg=ACCENT)
                self.status_lbl.configure(text="Wi-Fi Server Online · Waiting for Phone")
        self._append_log(message)

    def _append_log(self, msg: str) -> None:
        ts = datetime.datetime.now().strftime("%H:%M:%S")
        self.log_text.configure(state="normal")
        self.log_text.insert(tk.END, f"[{ts}] {msg}\n")
        self.log_text.see(tk.END)
        self.log_text.configure(state="disabled")

    def run(self) -> None:
        self.root.mainloop()
