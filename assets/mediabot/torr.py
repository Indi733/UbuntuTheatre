#!/usr/bin/env python3
"""
torr.py — Herramienta CLI para buscar torrents y enviarlos al qBittorrent remoto.
Diseñada para ser usada por Claude AI como herramienta de terminal.

Uso:
  python torr.py search "Oppenheimer"
  python torr.py search "Breaking Bad S03E05" --source tpb
  python torr.py add "magnet:?xt=urn:btih:..." --category "Series"
  python torr.py add "magnet:?xt=urn:btih:..."
  python torr.py remove "magnet:?xt=urn:btih:..."

Requiere: pip install requests
"""

import argparse
import json
import re
import subprocess
import sys
import time
import concurrent.futures
import requests
from pathlib import Path
from urllib.parse import quote

# ── Configuración ─────────────────────────────────────────────────────────────
CONFIG_PATH = Path(__file__).parent / "config.json"


def load_config() -> dict:
    if not CONFIG_PATH.exists():
        sys.exit(f"[ERROR] No se encontró config.json en {CONFIG_PATH.parent}")
    with open(CONFIG_PATH, encoding="utf-8") as f:
        return json.load(f)


# ── Detección de calidad y tipo (misma lógica que iQbit/tpb.tsx) ──────────────
QUALITY_MAP = {
    "4K":    ["2160p", "4k", "uhd"],
    "1080p": ["1080p", "1080"],
    "720p":  ["720p", "720"],
    "480p":  ["480p"],
}

TYPE_MAP = {
    "BluRay": ["bluray", "bdrip", "brrip", "bdremux"],
    "WEB":    ["web-dl", "webrip", "webdl", "web"],
    "HDRip":  ["hdrip", "hdrip", "hdtv", "dvdrip"],
    "CAM":    ["cam", " ts ", "hdts", "telecine", "telesync", "hd-ts", "hd-cam"],
    "SCR":    ["scr", "dvdscr", "screener"],
}


def detect(name: str, mapping: dict) -> str:
    lower = name.lower()
    for label, keywords in mapping.items():
        if any(kw in lower for kw in keywords):
            return label
    return "Unknown"


def fmt_size(size_bytes) -> str:
    b = float(size_bytes)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if b < 1024:
            return f"{b:.1f} {unit}"
        b /= 1024
    return f"{b:.1f} PB"


# ── Búsqueda en The Pirate Bay ────────────────────────────────────────────────
TPB_API = "https://apibay.org/q.php"
TPB_TRACKERS = (
    "&tr=udp%3A%2F%2Ftracker.opentrackr.org%3A1337%2Fannounce"
    "&tr=udp%3A%2F%2Fopen.tracker.cl%3A1337%2Fannounce"
    "&tr=udp%3A%2F%2Ftracker.openbittorrent.com%3A80%2Fannounce"
)


def search_tpb(query: str) -> list:
    try:
        r = requests.get(TPB_API, params={"q": query, "cat": "0"}, timeout=8)
        r.raise_for_status()
        data = r.json()
        if not data or (len(data) == 1 and data[0].get("id") == "0"):
            return []
        results = []
        for t in data:
            name = t["name"]
            results.append({
                "source": "TPB",
                "title": name,
                "quality": detect(name, QUALITY_MAP),
                "type": detect(name, TYPE_MAP),
                "seeders": int(t.get("seeders", 0)),
                "leechers": int(t.get("leechers", 0)),
                "size": fmt_size(t.get("size", 0)),
                "magnet": f"magnet:?xt=urn:btih:{t['info_hash']}&dn={quote(name)}{TPB_TRACKERS}",
            })
        return results
    except Exception as e:
        print(f"[TPB error: {e}]", file=sys.stderr)
        return []


# ── Búsqueda en YTS con auto-descubrimiento de mirror ────────────────────────
YTS_MIRROR_POOL = [
    "https://yts.bz/api/v2/",
    "https://yts.mx/api/v2/",
    "https://yts.lt/api/v2/",
    "https://yts.pm/api/v2/",
    "https://yts.rs/api/v2/",
    "https://yts.torrentbay.net/api/v2/",
    "https://yts.proxyninja.org/api/v2/",
    "https://yify.mx/api/v2/",
    "https://yts.unblockit.how/api/v2/",
    "https://yts.unblockit.day/api/v2/",
]
YTS_TRACKERS = (
    "&tr=udp%3A%2F%2Fopen.demonii.com%3A1337%2Fannounce"
    "&tr=udp%3A%2F%2Ftracker.openbittorrent.com%3A80"
    "&tr=udp%3A%2F%2Ftracker.opentrackr.org%3A1337%2Fannounce"
)
YTS_CACHE_FILE = Path(__file__).parent / ".yts_mirror_cache.json"
YTS_CACHE_TTL = 86400  # 24 horas


def _test_mirror(base: str) -> str | None:
    try:
        r = requests.get(f"{base}list_movies.json", params={"limit": 1}, timeout=4)
        if r.status_code == 200 and r.json().get("data"):
            return base
    except Exception:
        pass
    return None


def _find_working_mirror() -> str | None:
    print("[YTS] Buscando mirror disponible...", file=sys.stderr)
    with concurrent.futures.ThreadPoolExecutor(max_workers=len(YTS_MIRROR_POOL)) as ex:
        futures = {ex.submit(_test_mirror, m): m for m in YTS_MIRROR_POOL}
        for future in concurrent.futures.as_completed(futures):
            result = future.result()
            if result:
                # cancela el resto en cuanto encuentra uno
                for f in futures:
                    f.cancel()
                return result
    return None


def _get_yts_mirror() -> str | None:
    if YTS_CACHE_FILE.exists():
        try:
            cache = json.loads(YTS_CACHE_FILE.read_text())
            if time.time() - cache.get("ts", 0) < YTS_CACHE_TTL:
                return cache["mirror"]
        except Exception:
            pass
    mirror = _find_working_mirror()
    if mirror:
        YTS_CACHE_FILE.write_text(json.dumps({"mirror": mirror, "ts": time.time()}))
    return mirror


def search_yts(query: str) -> list:
    mirror = _get_yts_mirror()
    if not mirror:
        print("[YTS] Ningún mirror disponible. Usando solo TPB.", file=sys.stderr)
        return []

    def _fetch(base: str) -> list:
        r = requests.get(
            f"{base}list_movies.json",
            params={"query_term": query, "sort_by": "seeds", "limit": 20},
            timeout=6,
        )
        r.raise_for_status()
        movies = r.json().get("data", {}).get("movies") or []
        results = []
        for movie in movies:
            for t in movie.get("torrents", []):
                title = (
                    f"{movie['title_english']} ({movie['year']}) "
                    f"[{t['quality']} {t['type']}]"
                )
                results.append({
                    "source": "YTS",
                    "title": title,
                    "quality": t["quality"],
                    "type": t["type"],
                    "seeders": int(t.get("seeds", 0)),
                    "leechers": int(t.get("peers", 0)),
                    "size": t.get("size", "?"),
                    "magnet": (
                        f"magnet:?xt=urn:btih:{t['hash']}"
                        f"&dn={quote(title)}{YTS_TRACKERS}"
                    ),
                })
        return results

    try:
        return _fetch(mirror)
    except Exception:
        # mirror cacheado falló — redescubrir y reintentar una vez
        YTS_CACHE_FILE.unlink(missing_ok=True)
        mirror = _find_working_mirror()
        if not mirror:
            return []
        YTS_CACHE_FILE.write_text(json.dumps({"mirror": mirror, "ts": time.time()}))
        try:
            return _fetch(mirror)
        except Exception as e:
            print(f"[YTS error: {e}]", file=sys.stderr)
            return []


# ── Búsqueda en BitSearch (indexador DHT — bueno para releases en castellano) ─
import html as _html

BITSEARCH_URL = "https://bitsearch.eu/search"


def search_bitsearch(query: str) -> list:
    try:
        r = requests.get(
            BITSEARCH_URL,
            params={"q": query, "sort": "seeders"},
            headers={"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36"},
            timeout=12,
        )
        r.raise_for_status()
    except Exception as e:
        print(f"[BitSearch error: {e}]", file=sys.stderr)
        return []

    results = []
    # Cada resultado empieza en su <h3> (enlace del título)
    for block in re.split(r"<h3[^>]*>", r.text)[1:]:
        m_title = re.search(r"<a[^>]*>\s*(.*?)\s*</a>", block, re.S)
        m_size = re.search(r'fa-download"></i>\s*<span>([\d.]+\s*[KMGT]?B)</span>', block)
        m_seed = re.search(r'<span class="font-medium">(\d+)</span>\s*<span>seeders', block)
        m_leech = re.search(r'<span class="font-medium">(\d+)</span>\s*<span>leechers', block)
        m_magnet = re.search(r'href="(magnet:[^"]+)"', block)
        if not (m_title and m_magnet):
            continue
        name = _html.unescape(re.sub(r"<[^>]+>", "", m_title.group(1))).strip()
        # Reconstruir el magnet con el título limpio (el dn original lleva "[Bitsearch.to]")
        m_hash = re.search(r"urn:btih:([a-fA-F0-9]{40})", m_magnet.group(1))
        if not m_hash:
            continue
        results.append({
            "source": "BitSearch",
            "title": name,
            "quality": detect(name, QUALITY_MAP),
            "type": detect(name, TYPE_MAP),
            "seeders": int(m_seed.group(1)) if m_seed else 0,
            "leechers": int(m_leech.group(1)) if m_leech else 0,
            "size": m_size.group(1) if m_size else "?",
            "magnet": f"magnet:?xt=urn:btih:{m_hash.group(1)}&dn={quote(name)}{TPB_TRACKERS}",
        })
    return results


# ── Enviar a qBittorrent ──────────────────────────────────────────────────────
def add_torrent(magnet: str, category: str, cfg: dict) -> tuple:
    base = f"http://{cfg['qbit_host']}:{cfg['qbit_port']}/api/v2"
    session = requests.Session()
    try:
        r = session.post(
            f"{base}/auth/login",
            data={"username": cfg["qbit_user"], "password": cfg["qbit_pass"]},
            timeout=5,
        )
        if r.text.strip() != "Ok.":
            return False, f"Login fallido: {r.text!r}"

        payload = {"urls": magnet}
        if category:
            payload["category"] = category

        r = session.post(f"{base}/torrents/add", data=payload, timeout=5)
        if r.text.strip() == "Ok.":
            return True, "Torrent añadido correctamente."
        return False, f"qBittorrent respondió: {r.text!r}"

    except requests.exceptions.ConnectionError:
        host = cfg["qbit_host"]
        port = cfg["qbit_port"]
        return False, f"No se pudo conectar a {host}:{port}. ¿Está encendido el PC?"
    except Exception as e:
        return False, str(e)


# ── Eliminar torrent de qBittorrent ──────────────────────────────────────────
def remove_torrent(magnet_or_hash: str, cfg: dict) -> tuple:
    m = re.search(r"urn:btih:([a-fA-F0-9]{40})", magnet_or_hash)
    if not m:
        return False, "No se pudo extraer el hash del magnet link."
    info_hash = m.group(1).lower()

    base = f"http://{cfg['qbit_host']}:{cfg['qbit_port']}/api/v2"
    session = requests.Session()
    try:
        r = session.post(
            f"{base}/auth/login",
            data={"username": cfg["qbit_user"], "password": cfg["qbit_pass"]},
            timeout=5,
        )
        if r.text.strip() != "Ok.":
            return False, f"Login fallido: {r.text!r}"
        r = session.post(
            f"{base}/torrents/delete",
            data={"hashes": info_hash, "deleteFiles": "true"},
            timeout=5,
        )
        if r.status_code == 200:
            return True, f"Torrent eliminado (hash {info_hash[:8]}…)."
        return False, f"qBittorrent respondió: {r.text!r}"
    except requests.exceptions.ConnectionError:
        return False, f"No se pudo conectar a {cfg['qbit_host']}:{cfg['qbit_port']}"
    except Exception as e:
        return False, str(e)


# ── Listar categorías reales de qBittorrent ───────────────────────────────────
def get_categories(cfg: dict) -> tuple:
    base = f"http://{cfg['qbit_host']}:{cfg['qbit_port']}/api/v2"
    session = requests.Session()
    try:
        r = session.post(
            f"{base}/auth/login",
            data={"username": cfg["qbit_user"], "password": cfg["qbit_pass"]},
            timeout=5,
        )
        if r.text.strip() != "Ok.":
            return None, f"Login fallido: {r.text!r}"
        r = session.get(f"{base}/torrents/categories", timeout=5)
        return r.json(), None
    except requests.exceptions.ConnectionError:
        return None, f"No se pudo conectar a {cfg['qbit_host']}:{cfg['qbit_port']}"
    except Exception as e:
        return None, str(e)


# ── Comandos ──────────────────────────────────────────────────────────────────
_SERIES_PATTERNS = ["s0", "s1", "s2", "s3", "s4", "s5", "season ", "temporada "]

def _looks_like_series(query: str) -> bool:
    q = query.lower()
    return any(p in q for p in _SERIES_PATTERNS)

_4K_TITLE_KEYWORDS = {"2160p", "4k uhd", " 4k", "uhd ", "[4k]", "(4k)"}
_BAD_TITLE_KEYWORDS = {"hdts", "telecine", "telesync", "hd-ts", "hd-cam", "screener", "dvdscr"}
_MIN_SEEDERS = 7
# El contenido en castellano es más escaso: umbral más bajo para no descartarlo todo
_MIN_SEEDERS_BY_SOURCE = {"BitSearch": 3}


def _hard_filter(results: list) -> list:
    """Elimina siempre: 4K, CAM/SCR/TS, y pocos seeders. La IA nunca verá estas opciones."""
    filtered = []
    for r in results:
        if r["quality"] == "4K":
            continue
        if r["type"] in ("CAM", "SCR"):
            continue
        if r["seeders"] < _MIN_SEEDERS_BY_SOURCE.get(r["source"], _MIN_SEEDERS):
            continue
        title_lower = r["title"].lower()
        if any(kw in title_lower for kw in _4K_TITLE_KEYWORDS):
            continue
        if any(kw in title_lower for kw in _BAD_TITLE_KEYWORDS):
            continue
        filtered.append(r)
    return filtered


def cmd_search(args, cfg):
    source = args.source or cfg.get("default_source", "all")

    # YTS solo tiene películas
    if source == "all" and _looks_like_series(args.query):
        source = "tpb"

    results = []
    if source in ("tpb", "all"):
        results += search_tpb(args.query)
    if source in ("yts", "all"):
        results += search_yts(args.query)
    if source == "bitsearch":
        results += search_bitsearch(args.query)

    if not results:
        print(json.dumps({"error": "No se encontraron resultados", "results": []}))
        return

    results = _hard_filter(results)

    if not results:
        print(json.dumps({"error": "No hay resultados válidos (todos eran 4K, CAM/SCR o tenían menos de 7 seeders)", "results": []}))
        return

    results.sort(key=lambda x: x["seeders"], reverse=True)
    for i, r in enumerate(results[:20], 1):
        r["index"] = i

    print(json.dumps(results[:20], ensure_ascii=False, indent=2))


def _spawn_plex_notify(magnet: str, category: str):
    m = re.search(r"urn:btih:([a-fA-F0-9]{40})", magnet, re.IGNORECASE)
    if not m:
        return
    notify = Path(__file__).parent / "plex_notify.py"
    kwargs = (
        {"creationflags": 0x00000008}  # DETACHED_PROCESS en Windows
        if sys.platform == "win32"
        else {"start_new_session": True}  # equivalente en Linux/Mac
    )
    subprocess.Popen(
        [sys.executable, str(notify), m.group(1).lower(), category],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        stdin=subprocess.DEVNULL,
        **kwargs,
    )


def cmd_add(args, cfg):
    category = args.category or ""
    ok, msg = add_torrent(args.magnet, category, cfg)
    if ok:
        _spawn_plex_notify(args.magnet, category)
    output = {
        "success": ok,
        "message": msg,
        "category": category or "(sin categoría)",
        "magnet_preview": args.magnet[:80] + "...",
    }
    print(json.dumps(output, ensure_ascii=False, indent=2))
    sys.exit(0 if ok else 1)


def cmd_remove(args, cfg):
    ok, msg = remove_torrent(args.magnet, cfg)
    print(json.dumps({"success": ok, "message": msg}, ensure_ascii=False, indent=2))
    sys.exit(0 if ok else 1)


def cmd_categories(args, cfg):
    cats, err = get_categories(cfg)
    if err:
        print(json.dumps({"error": err}))
        sys.exit(1)
    if not cats:
        print(json.dumps({"message": "No hay categorías configuradas en qBittorrent.", "categories": []}))
        return
    output = [
        {"name": name, "save_path": info.get("savePath", "")}
        for name, info in cats.items()
    ]
    print(json.dumps(output, ensure_ascii=False, indent=2))


def main():
    cfg = load_config()

    parser = argparse.ArgumentParser(
        description="torr.py — buscador de torrents controlado por Claude AI"
    )
    sub = parser.add_subparsers(dest="command")

    p_search = sub.add_parser("search", help="Buscar torrents")
    p_search.add_argument("query", help="Título a buscar")
    p_search.add_argument(
        "--source",
        choices=["tpb", "yts", "all", "bitsearch"],
        help="Fuente: tpb, yts, all (por defecto), o bitsearch (DHT — releases en castellano/dual)",
    )

    p_add = sub.add_parser("add", help="Añadir torrent a qBittorrent")
    p_add.add_argument("magnet", help="Enlace magnet completo")
    p_add.add_argument(
        "--category",
        help="Nombre exacto de la categoría en qBittorrent. Usa 'categories' para ver las disponibles.",
    )

    sub.add_parser("categories", help="Listar las categorías configuradas en qBittorrent")

    p_remove = sub.add_parser("remove", help="Eliminar un torrent de qBittorrent (torrent + archivos)")
    p_remove.add_argument("magnet", help="Enlace magnet usado al añadir el torrent")

    args = parser.parse_args()

    if args.command == "search":
        cmd_search(args, cfg)
    elif args.command == "add":
        cmd_add(args, cfg)
    elif args.command == "remove":
        cmd_remove(args, cfg)
    elif args.command == "categories":
        cmd_categories(args, cfg)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
