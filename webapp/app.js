/* ========================================================================
   DOMUS — Isometric Spatial PC Remote Engine (Mobile-First)
   ======================================================================== */
(() => {
  "use strict";

  const THEMES = ["dusk", "midnight", "kyoto"];
  const DEMO_CATALOG = {
    movies: [
      {
        id: "demo-m1", type: "movie", title: "Interstellar", year: 2014,
        resolution: "4K", ext: "MKV", size_mb: 14820, rating: 8.7,
        palette: ["#101A2C", "#274775", "#E89B54"], progress: 42, position: 4280, duration: 10140,
        overview: "A team of explorers travel through a wormhole in space in an attempt to ensure humanity's survival."
      },
      {
        id: "demo-m2", type: "movie", title: "The Batman", year: 2022,
        resolution: "1080P", ext: "MKV", size_mb: 6420, rating: 7.9,
        palette: ["#2A0E12", "#8E1F28", "#F09C7C"], progress: 0, position: 0, duration: 10560,
        overview: "When a sadistic serial killer begins murdering key political figures in Gotham, Batman investigates the city's hidden corruption."
      },
      {
        id: "demo-m3", type: "movie", title: "Inception", year: 2010,
        resolution: "1080P", ext: "MP4", size_mb: 4850, rating: 8.8,
        palette: ["#13212E", "#2C5978", "#90C8E8"], progress: 0, position: 0, duration: 8880,
        overview: "A skilled thief enters the dreams of others to plant an idea deep inside a target's subconscious."
      },
      {
        id: "demo-m4", type: "movie", title: "Dune: Part Two", year: 2024,
        resolution: "4K", ext: "MKV", size_mb: 16200, rating: 8.5,
        palette: ["#2B1B0F", "#9E5C28", "#F2C48D"], progress: 18, position: 1800, duration: 9960,
        overview: "Paul Atreides unites with the Fremen while on a warpath of revenge against the conspirators who destroyed his family."
      }
    ],
    series: [
      {
        id: "demo-s1", type: "series", title: "Mr. Robot", year: 2015,
        rating: 8.5, season_count: 2, episode_count: 4,
        palette: ["#181421", "#4E2434", "#E66B7A"],
        overview: "A brilliant cybersecurity engineer and vigilante hacker is recruited by a mysterious underground group.",
        seasons: [
          {
            season: 1,
            episodes: [
              { id: "demo-ep1", type: "episode", series_title: "Mr. Robot", season: 1, episode: 1, title: "eps1.0_hellofriend.mov", resolution: "1080P", ext: "MKV", size_mb: 1820, progress: 65, position: 2340, duration: 3600 },
              { id: "demo-ep2", type: "episode", series_title: "Mr. Robot", season: 1, episode: 2, title: "eps1.1_ones-and-zer0es.mpeg", resolution: "1080P", ext: "MKV", size_mb: 1640, progress: 0, position: 0, duration: 3100 }
            ]
          },
          {
            season: 2,
            episodes: [
              { id: "demo-ep3", type: "episode", series_title: "Mr. Robot", season: 2, episode: 1, title: "eps2.0_unm4sk-pt1.tc", resolution: "1080P", ext: "MKV", size_mb: 1710, progress: 0, position: 0, duration: 3000 },
              { id: "demo-ep4", type: "episode", series_title: "Mr. Robot", season: 2, episode: 2, title: "eps2.0_unm4sk-pt2.tc", resolution: "1080P", ext: "MKV", size_mb: 1690, progress: 0, position: 0, duration: 2980 }
            ]
          }
        ]
      },
      {
        id: "demo-s2", type: "series", title: "Daredevil", year: 2015,
        rating: 8.6, season_count: 1, episode_count: 2,
        palette: ["#260E14", "#7D1E2D", "#EB8A95"],
        overview: "Blind lawyer Matt Murdock fights injustice by day in the courtroom and by night on the streets of Hell's Kitchen.",
        seasons: [
          {
            season: 1,
            episodes: [
              { id: "demo-ep5", type: "episode", series_title: "Daredevil", season: 1, episode: 1, title: "Into the Ring", resolution: "1080P", ext: "MKV", size_mb: 1950, progress: 0, position: 0, duration: 3180 },
              { id: "demo-ep6", type: "episode", series_title: "Daredevil", season: 1, episode: 2, title: "Cut Man", resolution: "1080P", ext: "MKV", size_mb: 1890, progress: 0, position: 0, duration: 3120 }
            ]
          }
        ]
      }
    ],
    continue_watching: []
  };
  DEMO_CATALOG.continue_watching = [DEMO_CATALOG.movies[0], DEMO_CATALOG.series[0].seasons[0].episodes[0]];

  const state = {
    token: "",
    connected: false,
    demoMode: false,
    ws: null,
    pingMs: 0,
    deviceName: "Windows Laptop",
    activeRoom: "study",
    openDrawer: null,
    themeIdx: 0,
    lampDim: false,
    lockArmed: false,
    dragLock: false,
    catalog: DEMO_CATALOG,
    cinemaFilter: "all",
    cinemaSearch: "",
    vlc: { running: false, state: "stopped", time: 0, length: 0, filename: "" },
    bookmarks: [
      { name: "YouTube", url: "https://www.youtube.com" },
      { name: "Gmail", url: "https://mail.google.com" },
      { name: "Sheets", url: "https://sheets.google.com" },
      { name: "GitHub", url: "https://github.com" },
      { name: "Gemini", url: "https://gemini.google.com" },
      { name: "Netflix", url: "https://www.netflix.com" }
    ]
  };

  // --- Helpers ---
  const $ = (sel) => document.querySelector(sel);
  const $$ = (sel) => Array.from(document.querySelectorAll(sel));

  function haptic(ms = 12) {
    if (navigator.vibrate) {
      try { navigator.vibrate(ms); } catch (_) {}
    }
  }

  let toastTimer = null;
  function showToast(msg) {
    const el = $("#toast");
    el.textContent = msg;
    el.classList.add("show");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => el.classList.remove("show"), 2200);
  }

  function fmtTime(sec) {
    const s = Math.max(0, Math.floor(sec || 0));
    const h = Math.floor(s / 3600);
    const m = Math.floor((s % 3600) / 60);
    const r = s % 60;
    const pad = (n) => String(n).padStart(2, "0");
    return h > 0 ? `${h}:${pad(m)}:${pad(r)}` : `${pad(m)}:${pad(r)}`;
  }

  function escapeHtml(str) {
    return String(str || "").replace(/[&<>"']/g, (c) => ({
      "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
    }[c]));
  }

  // --- Token & WebSocket Connection ---
  function initToken() {
    const params = new URLSearchParams(window.location.search);
    const urlToken = params.get("token");
    if (urlToken) {
      state.token = urlToken;
      localStorage.setItem("domus_token", urlToken);
      try {
        window.history.replaceState({}, document.title, window.location.pathname);
      } catch (_) {}
    } else {
      state.token = localStorage.getItem("domus_token") || "";
    }
  }

  function sendWS(payload) {
    if (state.ws && state.ws.readyState === WebSocket.OPEN) {
      state.ws.send(JSON.stringify(payload));
      return true;
    }
    if (state.demoMode) {
      return false;
    }
    showToast("Not connected to PC Host");
    return false;
  }

  function connectWS() {
    const isFile = window.location.protocol === "file:";
    if (isFile || !state.token) {
      enableDemoMode();
      return;
    }
    const proto = window.location.protocol === "https:" ? "wss" : "ws";
    const url = `${proto}://${window.location.host}/ws?token=${encodeURIComponent(state.token)}`;
    try {
      const ws = new WebSocket(url);
      state.ws = ws;

      ws.onopen = () => {
        state.connected = true;
        state.demoMode = false;
        $("#connDot").classList.add("live");
        $("#islandTitle").textContent = `${state.deviceName} · Connected`;
        $("#islandSub").textContent = "Local Wi-Fi Bridge Active";
        fetchLibrary(false);
        pingServer();
      };

      ws.onmessage = (evt) => {
        try {
          const msg = JSON.parse(evt.data);
          handleServerMessage(msg);
        } catch (_) {}
      };

      ws.onclose = () => {
        state.connected = false;
        $("#connDot").classList.remove("live");
        $("#islandTitle").textContent = "Reconnecting to PC…";
        $("#islandSub").textContent = "Ensure same Wi-Fi & Domus Host is open";
        setTimeout(connectWS, 2500);
      };

      ws.onerror = () => {
        ws.close();
      };
    } catch (_) {
      enableDemoMode();
    }
  }

  function enableDemoMode() {
    state.demoMode = true;
    state.connected = false;
    $("#connDot").classList.remove("live");
    $("#islandTitle").textContent = "DOMUS · Preview Mode";
    $("#islandSub").textContent = "Scan PC Host QR on same Wi-Fi to control laptop";
    $("#roofTelemetryText").textContent = "CPU 18% · BAT 86%";
    $("#valCpu").textContent = "18%";
    $("#valRam").textContent = "44%";
    $("#valBat").textContent = "86%";
    $("#valPing").textContent = "DEMO";
    renderBookmarks();
    renderCinemaLibrary();
  }

  function pingServer() {
    if (!state.connected) return;
    sendWS({ type: "ping", ts: Date.now() });
    setTimeout(pingServer, 4000);
  }

  function handleServerMessage(msg) {
    if (msg.type === "pong" && msg.ts) {
      state.pingMs = Math.max(1, Date.now() - msg.ts);
      $("#valPing").textContent = `${state.pingMs}ms`;
      $("#islandTitle").textContent = `${state.deviceName} · ${state.pingMs}ms`;
    } else if (msg.type === "hello") {
      state.deviceName = msg.device_name || "Windows Laptop";
      if (Array.isArray(msg.bookmarks) && msg.bookmarks.length) {
        state.bookmarks = msg.bookmarks;
        renderBookmarks();
      }
      if (msg.telemetry) applyTelemetry(msg.telemetry);
    } else if (msg.type === "telemetry" && msg.data) {
      applyTelemetry(msg.data);
    } else if (msg.type === "play_ack") {
      if (msg.ok) {
        showToast(`Playing on PC: ${msg.title || "Video"}`);
        switchCinemaTab("remote");
      } else {
        showToast(msg.error || "Could not launch media");
      }
    } else if (msg.type === "toast" && msg.message) {
      showToast(msg.message);
    }
  }

  function applyTelemetry(t) {
    $("#valCpu").textContent = `${Math.round(t.cpu || 0)}%`;
    $("#valRam").textContent = `${Math.round(t.ram || 0)}%`;
    $("#valBat").textContent = `${Math.round(t.battery || 100)}%`;
    $("#roofTelemetryText").textContent = `CPU ${Math.round(t.cpu || 0)}% · BAT ${Math.round(t.battery || 100)}%`;
    if (t.active_window) {
      $("#islandSub").textContent = t.active_window;
    }
    if (t.active_room) {
      setLiveActiveRoom(t.active_room);
    }
    if (typeof t.volume === "number") {
      $("#ytVolSlider").value = t.volume;
      $("#sysVolSlider").value = t.volume;
      $("#ytVolVal").textContent = `${t.volume}%`;
      $("#sysVolVal").textContent = `${t.volume}%`;
    }
    if (t.vlc) {
      state.vlc = t.vlc;
      updateVlcRemoteUI(t.vlc);
    }
  }

  function setLiveActiveRoom(room) {
    state.activeRoom = room;
    $$(".iso-room").forEach((el) => {
      el.classList.toggle("active-live", el.dataset.room === room);
    });
    $$(".dock-btn").forEach((btn) => {
      btn.classList.toggle("active-room", btn.dataset.openRoom === room);
    });
  }

  // --- Room Drawers & Isometric Spatial Interactions ---
  function openRoomDrawer(room) {
    haptic(14);
    closeAllDrawers(false);
    state.openDrawer = room;
    const drawer = $(`#drawer-${room}`);
    if (!drawer) return;
    $("#drawerScrim").classList.add("open");
    drawer.classList.add("open");
    drawer.setAttribute("aria-hidden", "false");
    $$(".iso-room").forEach((el) => el.classList.toggle("selected", el.dataset.room === room));
    if (room === "cinema") {
      renderCinemaLibrary();
      if (state.connected) fetchLibrary(false);
    }
  }

  function closeAllDrawers(resetSelection = true) {
    state.openDrawer = null;
    $("#drawerScrim").classList.remove("open");
    $$(".room-drawer").forEach((d) => {
      d.classList.remove("open");
      d.setAttribute("aria-hidden", "true");
    });
    if (resetSelection) {
      $$(".iso-room").forEach((el) => el.classList.remove("selected"));
    }
    closeDetailOverlay();
  }

  function bindHouseInteractions() {
    // Clicking objects inside rooms performs instant spatial actions!
    $$(".iso-object").forEach((obj) => {
      obj.addEventListener("click", (e) => {
        e.stopPropagation();
        haptic(18);
        const action = obj.dataset.action;
        if (action === "quick-lamp") {
          state.lampDim = !state.lampDim;
          const level = state.lampDim ? 32 : 85;
          sendWS({ type: "system_action", action: "set_brightness", value: level });
          $("#sysBrightSlider").value = level;
          $("#sysBrightVal").textContent = `${level}%`;
          showToast(state.lampDim ? "Desk Lamp Dimmed · Screen 32%" : "Desk Lamp Bright · Screen 85%");
        } else if (action === "quick-yt-play") {
          sendWS({ type: "youtube_action", action: "play_pause" });
          showToast("YouTube Play / Pause");
        } else if (action === "quick-mute") {
          sendWS({ type: "system_action", action: "vol_mute" });
          const pulse = $(".speaker-pulse");
          if (pulse) {
            pulse.classList.remove("pulsing");
            void pulse.offsetWidth;
            pulse.classList.add("pulsing");
          }
          showToast("Toggled Laptop Mute");
        } else if (action === "quick-cinema") {
          openRoomDrawer("cinema");
        } else if (action === "quick-lock") {
          if (!state.lockArmed) {
            state.lockArmed = true;
            showToast("Tap front door again to Lock PC");
            setTimeout(() => { state.lockArmed = false; }, 3000);
          } else {
            state.lockArmed = false;
            sendWS({ type: "system_action", action: "lock" });
            showToast("Locking Windows PC…");
          }
        } else if (action === "quick-status") {
          showToast(state.connected ? `Connected · ${state.pingMs}ms LAN Wi-Fi` : "Preview Mode · Scan PC Host QR");
        }
      });
    });

    // Tapping rooms opens their slide-up drawer
    $$(".iso-room").forEach((roomEl) => {
      roomEl.addEventListener("click", () => openRoomDrawer(roomEl.dataset.room));
    });

    // Bottom Dock Buttons
    $$(".dock-btn").forEach((btn) => {
      btn.addEventListener("click", () => openRoomDrawer(btn.dataset.openRoom));
    });

    $("#drawerScrim").addEventListener("click", () => closeAllDrawers());
    $$("[data-close-drawer]").forEach((btn) => btn.addEventListener("click", () => closeAllDrawers()));

    // Dynamic Island Quick Play/Pause
    $("#islandQuickPlay").addEventListener("click", () => {
      haptic(15);
      if (state.activeRoom === "cinema" && state.vlc.running) {
        sendWS({ type: "vlc_action", action: "play_pause" });
      } else if (state.activeRoom === "youtube") {
        sendWS({ type: "youtube_action", action: "play_pause" });
      } else {
        sendWS({ type: "system_action", action: "media_play_pause" });
      }
      showToast("Play / Pause");
    });

    // Theme Switcher
    $("#themeToggleBtn").addEventListener("click", () => {
      haptic(12);
      state.themeIdx = (state.themeIdx + 1) % THEMES.length;
      const theme = THEMES[state.themeIdx];
      document.documentElement.setAttribute("data-theme", theme);
      const labels = { dusk: "Architectural Dusk", midnight: "Midnight Cinema", kyoto: "Kyoto Daylight" };
      showToast(`Lighting: ${labels[theme]}`);
    });
  }

  // --- THE STUDY: Chrome & 60fps Glass Trackpad ---
  function renderBookmarks() {
    const wrap = $("#bookmarkPills");
    wrap.innerHTML = state.bookmarks.map((b) =>
      `<button class="bm-pill" data-open-url="${escapeHtml(b.url)}">${escapeHtml(b.name)}</button>`
    ).join("");
    wrap.querySelectorAll(".bm-pill").forEach((btn) => {
      btn.addEventListener("click", () => {
        haptic(10);
        sendWS({ type: "chrome_open", query: btn.dataset.openUrl });
        showToast(`Opening ${btn.textContent} in Chrome`);
      });
    });
  }

  function bindStudyControls() {
    renderBookmarks();

    $("#chromeSearchForm").addEventListener("submit", (e) => {
      e.preventDefault();
      const q = $("#chromeQueryInput").value.trim();
      if (!q) return;
      haptic(12);
      sendWS({ type: "chrome_open", query: q });
      $("#chromeQueryInput").value = "";
      $("#chromeQueryInput").blur();
      showToast("Launched in Chrome");
    });

    $$("[data-chrome]").forEach((btn) => {
      btn.addEventListener("click", () => {
        haptic(10);
        sendWS({ type: "chrome_action", action: btn.dataset.chrome });
      });
    });

    $$("[data-chrome-tab]").forEach((btn) => {
      btn.addEventListener("click", () => {
        haptic(10);
        sendWS({ type: "chrome_action", action: "tab_index", value: Number(btn.dataset.chromeTab) });
        showToast(`Switched to Tab ${btn.dataset.chromeTab}`);
      });
    });

    // Air Keyboard
    $("#airKbToggle").addEventListener("click", () => {
      haptic(10);
      const box = $("#airKbBox");
      box.classList.toggle("hidden");
      $("#airKbToggle").classList.toggle("active", !box.classList.contains("hidden"));
      if (!box.classList.contains("hidden")) $("#airKbInput").focus();
    });

    $("#airKbForm").addEventListener("submit", (e) => {
      e.preventDefault();
      const txt = $("#airKbInput").value;
      if (!txt) return;
      sendWS({ type: "type_text", text: txt });
      $("#airKbInput").value = "";
      showToast("Typed on Laptop");
    });

    $$("[data-key]").forEach((btn) => {
      btn.addEventListener("click", () => {
        haptic(8);
        sendWS({ type: "key_press", key: btn.dataset.key });
      });
    });

    // Drag Lock
    $("#dragLockBtn").addEventListener("click", () => {
      haptic(14);
      state.dragLock = !state.dragLock;
      $("#dragLockBtn").textContent = state.dragLock ? "Drag: ON" : "Drag: Off";
      $("#dragLockBtn").classList.toggle("active", state.dragLock);
      sendWS({ type: "mouse_drag", active: state.dragLock });
    });

    // Mouse Buttons
    $("#leftClickBtn").addEventListener("click", () => { haptic(10); sendWS({ type: "mouse_click", button: "left" }); });
    $("#doubleClickBtn").addEventListener("click", () => { haptic(14); sendWS({ type: "mouse_click", button: "left", double: true }); });
    $("#rightClickBtn").addEventListener("click", () => { haptic(12); sendWS({ type: "mouse_click", button: "right" }); });

    // 60fps Multi-Touch Glass Trackpad
    const pad = $("#glassTrackpad");
    const ripple = $("#touchRipple");
    let lastX = 0, lastY = 0, startTime = 0, movedDist = 0, fingers = 0;

    pad.addEventListener("touchstart", (e) => {
      e.preventDefault();
      fingers = e.touches.length;
      const t = e.touches[0];
      lastX = t.clientX;
      lastY = t.clientY;
      startTime = Date.now();
      movedDist = 0;
      const rect = pad.getBoundingClientRect();
      ripple.style.left = `${t.clientX - rect.left}px`;
      ripple.style.top = `${t.clientY - rect.top}px`;
      ripple.style.transform = "translate(-50%, -50%) scale(1)";
    }, { passive: false });

    pad.addEventListener("touchmove", (e) => {
      e.preventDefault();
      const t = e.touches[0];
      const dx = t.clientX - lastX;
      const dy = t.clientY - lastY;
      lastX = t.clientX;
      lastY = t.clientY;
      movedDist += Math.hypot(dx, dy);

      const rect = pad.getBoundingClientRect();
      ripple.style.left = `${t.clientX - rect.left}px`;
      ripple.style.top = `${t.clientY - rect.top}px`;

      if (e.touches.length === 2) {
        sendWS({ type: "mouse_scroll", dy: Math.round(-dy * 4.5), dx: Math.round(dx * 3) });
      } else {
        const speed = Math.hypot(dx, dy);
        const gain = speed > 14 ? 2.4 : speed > 6 ? 1.75 : 1.25;
        sendWS({ type: "mouse_move", dx: dx * gain, dy: dy * gain });
      }
    }, { passive: false });

    pad.addEventListener("touchend", (e) => {
      e.preventDefault();
      ripple.style.transform = "translate(-50%, -50%) scale(0)";
      const dt = Date.now() - startTime;
      if (dt < 210 && movedDist < 10) {
        haptic(10);
        if (fingers === 2) {
          sendWS({ type: "mouse_click", button: "right" });
        } else {
          sendWS({ type: "mouse_click", button: "left" });
        }
      }
    }, { passive: false });
  }

  // --- YOUTUBE LOUNGE ---
  function bindYouTubeControls() {
    $("#ytSearchForm").addEventListener("submit", (e) => {
      e.preventDefault();
      const q = $("#ytQueryInput").value.trim();
      if (!q) return;
      haptic(14);
      sendWS({ type: "youtube_search", query: q });
      $("#ytQueryInput").value = "";
      $("#ytQueryInput").blur();
      showToast("Searching YouTube on Chrome");
    });

    $$("[data-yt]").forEach((btn) => {
      btn.addEventListener("click", () => {
        haptic(12);
        sendWS({ type: "youtube_action", action: btn.dataset.yt });
      });
    });

    $$("[data-yt-jump]").forEach((btn) => {
      btn.addEventListener("click", () => {
        haptic(10);
        const digit = Number(btn.dataset.ytJump);
        sendWS({ type: "youtube_action", action: "jump_pct", value: digit });
        showToast(`Jumped to ${digit * 10}%`);
      });
    });

    $("#ytVolSlider").addEventListener("input", (e) => {
      $("#ytVolVal").textContent = `${e.target.value}%`;
    });
    $("#ytVolSlider").addEventListener("change", (e) => {
      sendWS({ type: "system_action", action: "set_volume", value: Number(e.target.value) });
    });
  }

  // --- PRIVATE CINEMA (NETFLIX LOCAL LIBRARY & VLC REMOTE) ---
  async function fetchLibrary(rescan = false) {
    if (!state.token) return;
    try {
      const resp = await fetch(`/api/library?token=${encodeURIComponent(state.token)}&rescan=${rescan ? "true" : "false"}`);
      if (!resp.ok) return;
      const data = await resp.json();
      state.catalog = data;
      renderCinemaLibrary();
      if (rescan) showToast(`Scanned ${data.total_movies} Movies · ${data.total_series} Series`);
    } catch (_) {}
  }

  function switchCinemaTab(tab) {
    state.cinemaFilter = tab;
    $$(".c-tab").forEach((b) => b.classList.toggle("active", b.dataset.filter === tab));
    const isRemote = tab === "remote";
    $("#cinemaBrowseView").classList.toggle("hidden", isRemote);
    $("#cinemaRemoteView").classList.toggle("hidden", !isRemote);
    if (!isRemote) renderCinemaLibrary();
  }

  function posterStyle(item) {
    if (item.poster_url) {
      return `background-image:url('${item.poster_url}')`;
    }
    const p = item.palette || ["#1D2330", "#4A317A", "#E89B54"];
    return `background:linear-gradient(155deg, ${p[0]} 0%, ${p[1]} 65%, ${p[2]} 145%)`;
  }

  function renderPosterCard(item, isEpisode = false) {
    const title = isEpisode ? `${item.series_title}` : item.title;
    const sub = isEpisode
      ? `S${String(item.season).padStart(2, "0")}E${String(item.episode).padStart(2, "0")}`
      : item.type === "series"
        ? `${item.season_count || 1}S · ${item.episode_count || 0} Ep`
        : `${item.year || item.ext || "HD"}`;
    const badge = item.resolution || (item.rating ? `★ ${item.rating}` : "LOCAL");
    const prog = item.progress > 1 ? `<div class="progress-track"><div class="progress-fill" style="width:${Math.min(100, item.progress)}%"></div></div>` : "";
    return `
      <div class="poster-card ${item.poster_url ? "has-img" : ""}" style="${posterStyle(item)}" data-media-type="${item.type}" data-media-id="${escapeHtml(item.id)}">
        <div class="poster-top"><span class="poster-pill">${escapeHtml(badge)}</span></div>
        <div class="poster-bottom">
          <div class="poster-title">${escapeHtml(title)}</div>
          <div class="poster-meta">${escapeHtml(sub)}</div>
        </div>
        ${prog}
      </div>
    `;
  }

  function renderCinemaLibrary() {
    const q = state.cinemaSearch.trim().toLowerCase();
    const movies = (state.catalog.movies || []).filter((m) => !q || m.title.toLowerCase().includes(q));
    const series = (state.catalog.series || []).filter((s) => !q || s.title.toLowerCase().includes(q));
    const cw = (state.catalog.continue_watching || []).filter((c) => !q || (c.title || c.series_title || "").toLowerCase().includes(q));

    // Hero Spotlight
    const heroItem = cw[0] || movies[0] || series[0];
    const heroEl = $("#cinemaHero");
    if (heroItem && !q && state.cinemaFilter === "all") {
      const hTitle = heroItem.type === "episode" ? heroItem.series_title : heroItem.title;
      const hSub = heroItem.type === "episode"
        ? `Continue S${String(heroItem.season).padStart(2, "0")}E${String(heroItem.episode).padStart(2, "0")} · ${heroItem.title}`
        : heroItem.overview || `${heroItem.resolution || "HD"} Local Cinema File ready for VLC Fullscreen`;
      heroEl.innerHTML = `
        <div class="hero-card" style="${posterStyle(heroItem)}">
          <div class="hero-content">
            <div class="hero-badges">
              <span class="meta-chip gold">${heroItem.type === "series" ? "TV SERIES" : "FEATURE FILM"}</span>
              ${heroItem.resolution ? `<span class="meta-chip">${escapeHtml(heroItem.resolution)}</span>` : ""}
              ${heroItem.rating ? `<span class="meta-chip">★ ${heroItem.rating}</span>` : ""}
            </div>
            <h3 class="hero-title">${escapeHtml(hTitle)}</h3>
            <p class="hero-sub">${escapeHtml(hSub)}</p>
            <div class="hero-btns">
              <button class="btn-play-pc" id="heroPlayBtn">&#9654; ${heroItem.progress > 2 ? "Resume on PC" : "Play on PC"}</button>
              <button class="btn-info-pc" id="heroInfoBtn">Details</button>
            </div>
          </div>
        </div>
      `;
      $("#heroPlayBtn").addEventListener("click", () => {
        if (heroItem.type === "series") {
          const firstEp = heroItem.seasons?.[0]?.episodes?.[0];
          if (firstEp) playMediaOnPC(firstEp);
        } else {
          playMediaOnPC(heroItem);
        }
      });
      $("#heroInfoBtn").addEventListener("click", () => openMediaDetail(heroItem));
    } else {
      heroEl.innerHTML = "";
    }

    // Continue Watching Rail
    const cwSec = $("#continueWatchingSection");
    if (cw.length && state.cinemaFilter === "all") {
      cwSec.classList.remove("hidden");
      $("#continueWatchingRail").innerHTML = cw.map((c) => renderPosterCard(c, c.type === "episode")).join("");
    } else {
      cwSec.classList.add("hidden");
    }

    // Movies Section
    const showMovies = state.cinemaFilter === "all" || state.cinemaFilter === "movies";
    $("#moviesSection").classList.toggle("hidden", !showMovies);
    $("#moviesCount").textContent = `${movies.length}`;
    $("#moviesRail").innerHTML = movies.length
      ? movies.map((m) => renderPosterCard(m)).join("")
      : `<div style="color:var(--muted);font-size:13px;padding:12px 4px">No local movies found. Add folders in the Domus PC Host app.</div>`;

    // Series Section
    const showSeries = state.cinemaFilter === "all" || state.cinemaFilter === "series";
    $("#seriesSection").classList.toggle("hidden", !showSeries);
    $("#seriesCount").textContent = `${series.length}`;
    $("#seriesRail").innerHTML = series.length
      ? series.map((s) => renderPosterCard(s)).join("")
      : `<div style="color:var(--muted);font-size:13px;padding:12px 4px">No local TV series found yet.</div>`;

    // Bind poster clicks
    $$("#cinemaBrowseView .poster-card").forEach((card) => {
      card.addEventListener("click", () => {
        haptic(12);
        const id = card.dataset.mediaId;
        const type = card.dataset.mediaType;
        if (type === "series") {
          const s = (state.catalog.series || []).find((x) => x.id === id);
          if (s) openMediaDetail(s);
        } else {
          const m = (state.catalog.movies || []).find((x) => x.id === id)
            || (state.catalog.continue_watching || []).find((x) => x.id === id);
          if (m) openMediaDetail(m);
        }
      });
    });
  }

  function openMediaDetail(item) {
    const overlay = $("#mediaDetailOverlay");
    const box = $("#mediaDetailContent");
    overlay.classList.remove("hidden");

    if (item.type === "series") {
      const seasons = item.seasons || [];
      let activeSeasonIdx = 0;

      const renderSeriesSheet = () => {
        const curSeason = seasons[activeSeasonIdx] || { season: 1, episodes: [] };
        box.innerHTML = `
          <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:12px">
            <div>
              <span class="drawer-kicker cinema-text">TV SERIES · ${item.season_count || 1} SEASONS</span>
              <h2 style="margin:4px 0 6px;font-size:22px">${escapeHtml(item.title)}</h2>
            </div>
            <button class="close-btn" id="closeDetailBtn">&times;</button>
          </div>
          ${item.overview ? `<p style="font-size:13px;color:var(--muted);line-height:1.45;margin:4px 0 10px">${escapeHtml(item.overview)}</p>` : ""}
          <div class="season-pills">
            ${seasons.map((s, idx) => `<button class="season-pill ${idx === activeSeasonIdx ? "active" : ""}" data-sidx="${idx}">Season ${s.season}</button>`).join("")}
          </div>
          <div>
            ${curSeason.episodes.map((ep) => `
              <div class="episode-row" data-play-ep="${escapeHtml(ep.id)}">
                <div class="ep-num">E${String(ep.episode).padStart(2, "0")}</div>
                <div class="ep-info">
                  <div class="ep-title">${escapeHtml(ep.title)}</div>
                  <div class="ep-sub">${escapeHtml(ep.resolution || "HD")} · ${ep.size_mb || 0} MB${ep.progress > 2 ? ` · ${Math.round(ep.progress)}% watched` : ""}</div>
                </div>
                <span style="color:var(--amber);font-size:16px">&#9654;</span>
              </div>
            `).join("")}
          </div>
        `;
        $("#closeDetailBtn").addEventListener("click", closeDetailOverlay);
        box.querySelectorAll(".season-pill").forEach((btn) => {
          btn.addEventListener("click", () => {
            activeSeasonIdx = Number(btn.dataset.sidx);
            renderSeriesSheet();
          });
        });
        box.querySelectorAll(".episode-row").forEach((row) => {
          row.addEventListener("click", () => {
            const ep = curSeason.episodes.find((e) => e.id === row.dataset.playEp);
            if (ep) {
              closeDetailOverlay();
              playMediaOnPC(ep);
            }
          });
        });
      };
      renderSeriesSheet();
    } else {
      const displayTitle = item.type === "episode"
        ? `${item.series_title} · S${String(item.season).padStart(2, "0")}E${String(item.episode).padStart(2, "0")}`
        : item.title;
      box.innerHTML = `
        <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:12px">
          <div>
            <span class="drawer-kicker cinema-text">${escapeHtml(item.resolution || "HD")} · ${escapeHtml(item.ext || "VIDEO")} · ${item.size_mb || 0} MB</span>
            <h2 style="margin:4px 0 8px;font-size:22px">${escapeHtml(displayTitle)}</h2>
          </div>
          <button class="close-btn" id="closeDetailBtn">&times;</button>
        </div>
        ${item.overview ? `<p style="font-size:13.5px;color:var(--muted);line-height:1.5;margin:4px 0 18px">${escapeHtml(item.overview)}</p>` : ""}
        <div class="hero-btns">
          <button class="btn-play-pc" id="detailPlayBtn">&#9654; ${item.progress > 2 ? `Resume (${fmtTime(item.position)})` : "Play Fullscreen in VLC"}</button>
          ${item.progress > 2 ? `<button class="btn-info-pc" id="detailRestartBtn">Start Over</button>` : ""}
        </div>
      `;
      $("#closeDetailBtn").addEventListener("click", closeDetailOverlay);
      $("#detailPlayBtn").addEventListener("click", () => {
        closeDetailOverlay();
        playMediaOnPC(item, item.position || 0);
      });
      const restart = $("#detailRestartBtn");
      if (restart) {
        restart.addEventListener("click", () => {
          closeDetailOverlay();
          playMediaOnPC(item, 0);
        });
      }
    }
  }

  function closeDetailOverlay() {
    $("#mediaDetailOverlay").classList.add("hidden");
  }

  function playMediaOnPC(item, resumeSec = null) {
    haptic(18);
    const startAt = resumeSec !== null ? resumeSec : (item.position || 0);
    if (state.demoMode) {
      showToast(`Demo Play: ${item.title}`);
      updateVlcRemoteUI({ running: true, state: "playing", time: startAt || 120, length: item.duration || 5400, filename: item.title });
      switchCinemaTab("remote");
      return;
    }
    sendWS({ type: "play_media", id: item.id, resume: startAt });
  }

  function updateVlcRemoteUI(v) {
    $("#vlcTitle").textContent = v.running ? (v.filename || "VLC Media Player") : "No active VLC video";
    $("#vlcElapsed").textContent = fmtTime(v.time);
    $("#vlcDuration").textContent = fmtTime(v.length);
    $("#vlcStateLbl").textContent = v.state === "playing" ? "PAUSE" : "PLAY";
    if (v.length > 0) {
      $("#vlcSeekSlider").max = Math.floor(v.length);
      $("#vlcSeekSlider").value = Math.floor(v.time || 0);
    }
  }

  function bindCinemaControls() {
    $$(".c-tab").forEach((btn) => {
      btn.addEventListener("click", () => {
        haptic(10);
        switchCinemaTab(btn.dataset.filter);
      });
    });

    $("#cinemaSearchInput").addEventListener("input", (e) => {
      state.cinemaSearch = e.target.value;
      renderCinemaLibrary();
    });

    $("#rescanLibBtn").addEventListener("click", () => {
      haptic(14);
      if (state.demoMode) {
        showToast("Demo Library Ready");
      } else {
        showToast("Scanning PC folders…");
        fetchLibrary(true);
      }
    });

    $("#mediaDetailOverlay").addEventListener("click", (e) => {
      if (e.target.id === "mediaDetailOverlay") closeDetailOverlay();
    });

    $$("[data-vlc]").forEach((btn) => {
      btn.addEventListener("click", () => {
        haptic(12);
        sendWS({ type: "vlc_action", action: btn.dataset.vlc });
      });
    });

    $("#vlcSeekSlider").addEventListener("change", (e) => {
      sendWS({ type: "vlc_action", action: "seek", value: Number(e.target.value) });
    });
  }

  // --- UTILITY ATRIUM CONTROLS ---
  function bindUtilityControls() {
    $$("[data-sys]").forEach((btn) => {
      btn.addEventListener("click", () => {
        haptic(12);
        const act = btn.dataset.sys;
        if (act === "lock" || act === "sleep") {
          if (!confirm(`Are you sure you want to ${act} your laptop?`)) return;
        }
        sendWS({ type: "system_action", action: act });
      });
    });

    $("#sysVolSlider").addEventListener("input", (e) => {
      $("#sysVolVal").textContent = `${e.target.value}%`;
    });
    $("#sysVolSlider").addEventListener("change", (e) => {
      sendWS({ type: "system_action", action: "set_volume", value: Number(e.target.value) });
    });

    $("#sysBrightSlider").addEventListener("input", (e) => {
      $("#sysBrightVal").textContent = `${e.target.value}%`;
    });
    $("#sysBrightSlider").addEventListener("change", (e) => {
      sendWS({ type: "system_action", action: "set_brightness", value: Number(e.target.value) });
    });

    $("#sendClipBtn").addEventListener("click", () => {
      const txt = $("#clipInput").value;
      if (!txt) return;
      haptic(12);
      sendWS({ type: "clipboard_set", text: txt });
      if (state.demoMode) showToast("Demo: Copied to Laptop Clipboard");
    });

    $("#pullClipBtn").addEventListener("click", async () => {
      haptic(12);
      if (state.demoMode) {
        $("#clipInput").value = "https://github.com/domus-spatial-remote";
        showToast("Demo: Pulled Laptop Clipboard");
        return;
      }
      try {
        const r = await fetch(`/api/clipboard?token=${encodeURIComponent(state.token)}`);
        const d = await r.json();
        $("#clipInput").value = d.text || "";
        showToast("Pulled from Laptop Clipboard");
      } catch (_) {
        showToast("Failed to read PC clipboard");
      }
    });

    $("#peekScreenBtn").addEventListener("click", async () => {
      haptic(14);
      if (state.demoMode) {
        showToast("Connect to PC Host to capture live laptop screen");
        return;
      }
      const btn = $("#peekScreenBtn");
      btn.textContent = "Capturing…";
      try {
        const r = await fetch(`/api/screenshot?token=${encodeURIComponent(state.token)}`);
        const d = await r.json();
        if (d.ok && d.image) {
          const img = $("#peekImg");
          img.src = `data:image/jpeg;base64,${d.image}`;
          img.classList.remove("hidden");
        } else {
          showToast("Screenshot unavailable");
        }
      } catch (_) {
        showToast("Failed to capture screen");
      } finally {
        btn.textContent = "Capture Live Laptop Snapshot";
      }
    });
  }

  // --- Boot ---
  initToken();
  bindHouseInteractions();
  bindStudyControls();
  bindYouTubeControls();
  bindCinemaControls();
  bindUtilityControls();
  setLiveActiveRoom("study");
  connectWS();
})();
