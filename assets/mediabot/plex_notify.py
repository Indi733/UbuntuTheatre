#!/usr/bin/env python3
"""
plex_notify.py — Espera a que UN torrent concreto termine y refresca Plex.

Se lanza automáticamente desde torr.py al añadir un torrent. No hace nada más.
Uso: python plex_notify.py <hash> <category>
"""

import json
import sys
import time
import requests
from pathlib import Path

if len(sys.argv) < 2:
    sys.exit(0)

BASE      = Path(__file__).parent
cfg       = json.loads((BASE / "config.json").read_text(encoding="utf-8"))
INFO_HASH = sys.argv[1].lower()
CATEGORY  = sys.argv[2] if len(sys.argv) > 2 else ""

PLEX_HOST           = cfg.get("plex_host", "192.168.1.132")
PLEX_PORT           = cfg.get("plex_port", "32400")
PLEX_TOKEN          = cfg.get("plex_token", "")
PLEX_MOVIES_SECTION = cfg.get("plex_movies_section", "1")
PLEX_SERIES_SECTION = cfg.get("plex_series_section", "2")
SERIES_CATEGORY     = cfg.get("series_category", "Series")
QBIT_BASE           = f"http://{cfg['qbit_host']}:{cfg['qbit_port']}/api/v2"

POLL_INTERVAL = 60
MAX_POLLS     = 24 * 60  # máximo 1 día de polling, luego sale solo


def torrent_state() -> str:
    """Devuelve 'completed', 'active' o 'gone'."""
    try:
        s = requests.Session()
        r = s.post(
            f"{QBIT_BASE}/auth/login",
            data={"username": cfg["qbit_user"], "password": cfg["qbit_pass"]},
            timeout=5,
        )
        if r.text.strip() != "Ok.":
            return "active"
        r = s.get(
            f"{QBIT_BASE}/torrents/info",
            params={"hashes": INFO_HASH},
            timeout=5,
        )
        torrents = [t for t in r.json() if t["hash"].lower() == INFO_HASH]
        if not torrents:
            return "gone"
        return "completed" if torrents[0].get("progress", 0) >= 1.0 else "active"
    except Exception:
        return "active"


def refresh_plex(section_id: str):
    try:
        requests.get(
            f"http://{PLEX_HOST}:{PLEX_PORT}/library/sections/{section_id}/refresh",
            params={"X-Plex-Token": PLEX_TOKEN},
            timeout=5,
        )
    except Exception:
        pass


def delete_torrent_entry():
    """Borra la entrada del torrent (NO los archivos, que para entonces ya están
    movidos al disco externo). Sin esto qBittorrent acumula errores 'missing files'."""
    try:
        s = requests.Session()
        r = s.post(
            f"{QBIT_BASE}/auth/login",
            data={"username": cfg["qbit_user"], "password": cfg["qbit_pass"]},
            timeout=5,
        )
        if r.text.strip() != "Ok.":
            return
        s.post(
            f"{QBIT_BASE}/torrents/delete",
            data={"hashes": INFO_HASH, "deleteFiles": "false"},
            timeout=5,
        )
    except Exception:
        pass


if not PLEX_TOKEN:
    sys.exit(0)

for _ in range(MAX_POLLS):
    state = torrent_state()
    if state == "completed":
        break
    if state == "gone":
        sys.exit(0)  # borrado manualmente, no hay nada que hacer
    time.sleep(POLL_INTERVAL)
else:
    sys.exit(0)  # timeout: 3 días sin completar, salir silenciosamente

time.sleep(15 * 60)  # cortesía: deja que Plex detecte los archivos antes de escanear

section = PLEX_SERIES_SECTION if CATEGORY == SERIES_CATEGORY else PLEX_MOVIES_SECTION
refresh_plex(section)
delete_torrent_entry()
