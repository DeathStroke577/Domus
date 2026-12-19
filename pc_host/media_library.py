"""Smart Local Movies & TV Series Scanner with Episode Parsing & Optional TMDB Posters."""
import hashlib
import json
import os
import re
import threading
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from config import CACHE_DIR, ConfigManager

VIDEO_EXTS = {".mp4", ".mkv", ".avi", ".mov", ".m4v", ".webm", ".wmv", ".ts"}
IGNORE_KEYWORDS = {
    "sample", "trailer", "screen recording", "screenrecording", "bandicam",
    "obs ", "whatsapp video", "vid_20", "pxl_", "img_", "clipchamp",
}
JUNK_TOKENS = re.compile(
    r"\b(2160p|4k|1080p|720p|480p|bluray|brrip|web-dl|webdl|webrip|hdrip|dvdrip|"
    r"x264|x265|h264|h265|hevc|10bit|aac|ac3|dts|atmos|yify|yts|rarbg|psa|amzn|"
    r"nf|ddp5|5\.1|dual|audio|hindi|english|esub|hc|proper|repack|extended|uncut)\b",
    re.IGNORECASE,
)
EPISODE_RE = re.compile(
    r"(?:^|[\s._\-\[])(?:S(?P<s>\d{1,2})[\s._-]*E(?P<e>\d{1,3})|(?P<s2>\d{1,2})x(?P<e2>\d{1,3})|(?:Season|S)[\s._-]*(?P<s3>\d{1,2})[\s._-]*(?:Episode|Ep|E)[\s._-]*(?P<e3>\d{1,3}))",
    re.IGNORECASE,
)
EP_ONLY_RE = re.compile(r"(?:^|[\s._\-])(?:Episode|Ep|E)[\s._-]*(?P<e>\d{1,3})(?:[\s._\-]|$)", re.IGNORECASE)
SEASON_DIR_RE = re.compile(r"(?:Season|S)[\s._-]*(?P<s>\d{1,2})", re.IGNORECASE)
YEAR_RE = re.compile(r"(?:^|[\s._(\[])((?:19|20)\d{2})(?:[\s._)\]]|$)")
RES_RE = re.compile(r"(2160p|4k|1080p|720p|480p)", re.IGNORECASE)

PALETTES = [
    ["#2B1810", "#9E3B24", "#E6A57E"],
    ["#0F1D2B", "#1E4B72", "#79B8E8"],
    ["#1A1528", "#4A317A", "#C4A7F2"],
    ["#12231B", "#266047", "#8ED5B0"],
    ["#261420", "#7D284D", "#EA9AB9"],
    ["#1F1C14", "#6B5828", "#E3C978"],
    ["#141B24", "#364C63", "#A4BFD9"],
    ["#241612", "#8A3F2B", "#F0B695"],
]


def _make_id(path_str: str) -> str:
    return hashlib.sha1(path_str.lower().encode("utf-8")).hexdigest()[:14]


def _clean_title(raw: str) -> str:
    s = re.sub(r"[\._]+", " ", raw)
    s = re.sub(r"\[[^\]]*\]|\([^)]*\)", " ", s)
    s = JUNK_TOKENS.sub(" ", s)
    s = re.sub(r"\s+", " ", s).strip(" -_.")
    return s.title() if s.islower() else s


def _palette_for(title: str) -> List[str]:
    idx = int(hashlib.md5(title.encode("utf-8")).hexdigest(), 16) % len(PALETTES)
    return PALETTES[idx]


class MediaLibrary:
    def __init__(self, config: ConfigManager) -> None:
        self.config = config
        self._lock = threading.Lock()
        self.movies: List[Dict[str, Any]] = []
        self.series: List[Dict[str, Any]] = []
        self.by_id: Dict[str, Dict[str, Any]] = {}
        self._tmdb_meta_file = CACHE_DIR / "tmdb_meta.json"
        self._tmdb_cache: Dict[str, Dict[str, Any]] = self._load_tmdb_cache()

    def _load_tmdb_cache(self) -> Dict[str, Dict[str, Any]]:
        if self._tmdb_meta_file.exists():
            try:
                return json.loads(self._tmdb_meta_file.read_text(encoding="utf-8"))
            except Exception:
                pass
        return {}

    def _save_tmdb_cache(self) -> None:
        try:
            self._tmdb_meta_file.write_text(json.dumps(self._tmdb_cache, indent=2), encoding="utf-8")
        except Exception:
            pass

    def scan(self) -> Dict[str, Any]:
        folders = self.config.data.get("media_folders", [])
        movies: List[Dict[str, Any]] = []
        series_map: Dict[str, Dict[str, Any]] = {}
        by_id: Dict[str, Dict[str, Any]] = {}

        for root_str in folders:
            root = Path(root_str)
            if not root.exists() or not root.is_dir():
                continue
            for dirpath, dirnames, filenames in os.walk(root):
                dirnames[:] = [d for d in dirnames if not d.startswith((".", "$", "__"))]
                cur_dir = Path(dirpath)
                local_poster = self._find_local_poster(cur_dir)

                for fname in filenames:
                    ext = Path(fname).suffix.lower()
                    if ext not in VIDEO_EXTS:
                        continue
                    low = fname.lower()
                    if any(k in low for k in IGNORE_KEYWORDS):
                        continue
                    full_path = cur_dir / fname
                    try:
                        stat = full_path.stat()
                        size_mb = round(stat.st_size / (1024 * 1024), 1)
                        if size_mb < 25 and not EPISODE_RE.search(fname):
                            continue
                        mtime = stat.st_mtime
                    except OSError:
                        continue

                    mid = _make_id(str(full_path))
                    res_m = RES_RE.search(fname)
                    resolution = res_m.group(1).upper() if res_m else "HD"
                    year_m = YEAR_RE.search(fname) or YEAR_RE.search(cur_dir.name)
                    year = int(year_m.group(1)) if year_m else None

                    ep_info = self._detect_episode(fname, cur_dir, root)
                    hist = self.config.history.get(mid, {})

                    if ep_info:
                        show_title, season_num, ep_num, ep_title = ep_info
                        show_key = show_title.lower()
                        if show_key not in series_map:
                            sid = _make_id("series::" + show_key)
                            show_poster = local_poster or self._find_local_poster(cur_dir.parent)
                            series_map[show_key] = {
                                "id": sid,
                                "type": "series",
                                "title": show_title,
                                "year": year,
                                "palette": _palette_for(show_title),
                                "poster_url": self._resolve_poster_url(sid, show_title, "tv", year, show_poster),
                                "overview": self._tmdb_cache.get(sid, {}).get("overview", ""),
                                "rating": self._tmdb_cache.get(sid, {}).get("rating"),
                                "seasons": {},
                                "latest_mtime": mtime,
                            }
                        ep_obj = {
                            "id": mid,
                            "type": "episode",
                            "series_id": series_map[show_key]["id"],
                            "series_title": show_title,
                            "season": season_num,
                            "episode": ep_num,
                            "title": ep_title or f"Episode {ep_num:02d}",
                            "filename": fname,
                            "path": str(full_path),
                            "size_mb": size_mb,
                            "ext": ext.lstrip(".").upper(),
                            "resolution": resolution,
                            "mtime": mtime,
                            "progress": hist.get("percent", 0),
                            "position": hist.get("position", 0),
                            "duration": hist.get("duration", 0),
                        }
                        s_key = str(season_num)
                        series_map[show_key]["seasons"].setdefault(s_key, []).append(ep_obj)
                        series_map[show_key]["latest_mtime"] = max(series_map[show_key]["latest_mtime"], mtime)
                        by_id[mid] = ep_obj
                    else:
                        stem = Path(fname).stem
                        if year_m and year_m.start() > 2:
                            raw_title = stem[:year_m.start()]
                        else:
                            raw_title = stem
                        title = _clean_title(raw_title) or stem
                        movie_obj = {
                            "id": mid,
                            "type": "movie",
                            "title": title,
                            "year": year,
                            "filename": fname,
                            "path": str(full_path),
                            "size_mb": size_mb,
                            "ext": ext.lstrip(".").upper(),
                            "resolution": resolution,
                            "mtime": mtime,
                            "palette": _palette_for(title),
                            "poster_url": self._resolve_poster_url(mid, title, "movie", year, local_poster),
                            "overview": self._tmdb_cache.get(mid, {}).get("overview", ""),
                            "rating": self._tmdb_cache.get(mid, {}).get("rating"),
                            "progress": hist.get("percent", 0),
                            "position": hist.get("position", 0),
                            "duration": hist.get("duration", 0),
                        }
                        movies.append(movie_obj)
                        by_id[mid] = movie_obj

        series_list: List[Dict[str, Any]] = []
        for s in series_map.values():
            ordered_seasons = []
            total_eps = 0
            for s_num in sorted(s["seasons"].keys(), key=lambda x: int(x)):
                eps = sorted(s["seasons"][s_num], key=lambda e: (e["episode"], e["filename"]))
                total_eps += len(eps)
                ordered_seasons.append({"season": int(s_num), "episodes": eps})
            s["seasons"] = ordered_seasons
            s["episode_count"] = total_eps
            s["season_count"] = len(ordered_seasons)
            series_list.append(s)

        movies.sort(key=lambda m: m["mtime"], reverse=True)
        series_list.sort(key=lambda s: s["latest_mtime"], reverse=True)

        with self._lock:
            self.movies = movies
            self.series = series_list
            self.by_id = by_id

        if self.config.data.get("tmdb_api_key"):
            threading.Thread(target=self._enrich_tmdb_background, daemon=True).start()

        return self.get_catalog()

    def _detect_episode(self, fname: str, cur_dir: Path, root: Path) -> Optional[Tuple[str, int, int, str]]:
        stem = Path(fname).stem
        m = EPISODE_RE.search(stem)
        if m:
            s_num = int(m.group("s") or m.group("s2") or m.group("s3"))
            e_num = int(m.group("e") or m.group("e2") or m.group("e3"))
            prefix = stem[:m.start()].strip(" ._-")
            suffix = stem[m.end():].strip(" ._-")
            show_title = _clean_title(prefix)
            if not show_title:
                if SEASON_DIR_RE.search(cur_dir.name) and cur_dir.parent != root:
                    show_title = _clean_title(cur_dir.parent.name)
                elif cur_dir != root:
                    show_title = _clean_title(cur_dir.name)
            ep_title = _clean_title(suffix)
            return (show_title or "TV Series", s_num, e_num, ep_title)

        sm = SEASON_DIR_RE.search(cur_dir.name)
        if sm and cur_dir.parent != root:
            s_num = int(sm.group("s"))
            em = EP_ONLY_RE.search(stem) or re.match(r"^(\d{1,2})[\s._-]", stem)
            e_num = int(em.group("e") if (em and "e" in em.groupdict()) else (em.group(1) if em else 1))
            show_title = _clean_title(cur_dir.parent.name)
            return (show_title or cur_dir.parent.name, s_num, e_num, _clean_title(stem))
        return None

    def _find_local_poster(self, directory: Path) -> Optional[Path]:
        for name in ["poster.jpg", "poster.png", "folder.jpg", "cover.jpg", "backdrop.jpg"]:
            p = directory / name
            if p.exists():
                return p
        return None

    def _resolve_poster_url(self, item_id: str, title: str, kind: str, year: Optional[int], local_poster: Optional[Path]) -> Optional[str]:
        cached_jpg = CACHE_DIR / f"{item_id}.jpg"
        if cached_jpg.exists():
            return f"/api/poster/{item_id}"
        if local_poster and local_poster.exists():
            self._tmdb_cache.setdefault(item_id, {})["local_path"] = str(local_poster)
            return f"/api/poster/{item_id}"
        return None

    def get_poster_path(self, item_id: str) -> Optional[Path]:
        cached_jpg = CACHE_DIR / f"{item_id}.jpg"
        if cached_jpg.exists():
            return cached_jpg
        lp = self._tmdb_cache.get(item_id, {}).get("local_path")
        if lp and Path(lp).exists():
            return Path(lp)
        return None

    def _enrich_tmdb_background(self) -> None:
        api_key = (self.config.data.get("tmdb_api_key") or "").strip()
        if not api_key:
            return
        items: List[Tuple[str, str, str, Optional[int]]] = []
        with self._lock:
            for m in self.movies:
                items.append((m["id"], m["title"], "movie", m.get("year")))
            for s in self.series:
                items.append((s["id"], s["title"], "tv", s.get("year")))

        updated = False
        for item_id, title, kind, year in items:
            if (CACHE_DIR / f"{item_id}.jpg").exists() and item_id in self._tmdb_cache:
                continue
            try:
                q = urllib.parse.quote_plus(title)
                url = f"https://api.themoviedb.org/3/search/{kind}?api_key={api_key}&query={q}"
                if year:
                    url += f"&{'year' if kind == 'movie' else 'first_air_date_year'}={year}"
                with urllib.request.urlopen(url, timeout=4) as r:
                    data = json.loads(r.read().decode("utf-8"))
                results = data.get("results") or []
                if not results:
                    continue
                hit = results[0]
                poster_path = hit.get("poster_path")
                if poster_path:
                    img_url = f"https://image.tmdb.org/t/p/w500{poster_path}"
                    urllib.request.urlretrieve(img_url, CACHE_DIR / f"{item_id}.jpg")
                self._tmdb_cache[item_id] = {
                    "overview": hit.get("overview", ""),
                    "rating": round(float(hit.get("vote_average", 0)), 1) if hit.get("vote_average") else None,
                    "poster_url": f"/api/poster/{item_id}" if poster_path else None,
                }
                updated = True
            except Exception:
                continue

        if updated:
            self._save_tmdb_cache()
            with self._lock:
                for m in self.movies:
                    meta = self._tmdb_cache.get(m["id"])
                    if meta:
                        m["overview"] = meta.get("overview", "")
                        m["rating"] = meta.get("rating")
                        if (CACHE_DIR / f"{m['id']}.jpg").exists():
                            m["poster_url"] = f"/api/poster/{m['id']}"
                for s in self.series:
                    meta = self._tmdb_cache.get(s["id"])
                    if meta:
                        s["overview"] = meta.get("overview", "")
                        s["rating"] = meta.get("rating")
                        if (CACHE_DIR / f"{s['id']}.jpg").exists():
                            s["poster_url"] = f"/api/poster/{s['id']}"

    def get_catalog(self) -> Dict[str, Any]:
        with self._lock:
            cw = []
            for mid, hist in sorted(self.config.history.items(), key=lambda kv: kv[1].get("updated_at", 0), reverse=True):
                item = self.by_id.get(mid)
                if item and 1 <= hist.get("percent", 0) < 95:
                    entry = dict(item)
                    entry["progress"] = hist.get("percent", 0)
                    entry["position"] = hist.get("position", 0)
                    cw.append(entry)
            return {
                "movies": self.movies,
                "series": self.series,
                "continue_watching": cw[:12],
                "total_movies": len(self.movies),
                "total_series": len(self.series),
                "folders": self.config.data.get("media_folders", []),
            }
