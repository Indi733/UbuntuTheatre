#!/usr/bin/env python3
"""
app.py — MediaBot web chat.
Proveedores: Gemini (primario) → Groq (fallback).
Modos: Torrents (TPB/YTS → qBittorrent) y eMule (HispaShare → aMule).
"""

import datetime
import json
import re
import subprocess
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

from flask import Flask, jsonify, render_template, request
from google import genai
from google.genai import types

import hispashare as _hs
from emule import aMuleClient


BASE = Path(__file__).parent
app = Flask(__name__)
app.config["TEMPLATES_AUTO_RELOAD"] = True

# ── Contador diario de peticiones Gemini ──────────────────────────────────────
_GEMINI_DAILY_LIMIT  = 500
_COUNTER_FILE        = BASE / "gemini_counter.json"
_gemini_used_today   = 0
_gemini_counter_date = datetime.date.today()

def _counter_load():
    global _gemini_used_today, _gemini_counter_date
    try:
        data = json.loads(_COUNTER_FILE.read_text(encoding="utf-8"))
        stored = datetime.date.fromisoformat(data["date"])
        if stored == datetime.date.today():
            _gemini_used_today = int(data.get("used", 0))
    except Exception:
        pass

def _counter_save():
    try:
        _COUNTER_FILE.write_text(
            json.dumps({"date": str(datetime.date.today()), "used": _gemini_used_today}),
            encoding="utf-8",
        )
    except Exception:
        pass

def _counter_check_reset():
    global _gemini_used_today, _gemini_counter_date
    today = datetime.date.today()
    if _gemini_counter_date != today:
        _gemini_used_today   = 0
        _gemini_counter_date = today
        _counter_save()

def _counter_remaining() -> int:
    _counter_check_reset()
    return max(0, _GEMINI_DAILY_LIMIT - _gemini_used_today)

def _counter_increment():
    global _gemini_used_today
    _counter_check_reset()
    _gemini_used_today += 1
    _counter_save()

_counter_load()

# ── Configuración ──────────────────────────────────────────────────────────────
cfg = json.loads((BASE / "config.json").read_text(encoding="utf-8"))

def _load_keys(list_key: str, single_key: str) -> list[str]:
    keys = [k.strip() for k in cfg.get(list_key) or [] if k.strip()]
    if not keys:
        s = cfg.get(single_key, "").strip()
        if s:
            keys = [s]
    return keys

_gemini_keys = _load_keys("gemini_api_keys", "gemini_api_key")
_groq_keys   = _load_keys("groq_api_keys",   "groq_api_key")

if not _gemini_keys and not _groq_keys:
    print("Error: configura gemini_api_keys o groq_api_keys en config.json", file=sys.stderr)
    sys.exit(1)

GEMINI_PROMPT       = (BASE / "GEMINI.md").read_text(encoding="utf-8")
GROQ_PROMPT         = (BASE / "GROQ.md").read_text(encoding="utf-8")
GEMINI_EMULE_PROMPT = (BASE / "GEMINI_EMULE.md").read_text(encoding="utf-8")

# ── Tabla de IDs (Gemini/Groq nunca ven un magnet link) ───────────────────────
_magnet_store: dict[int, str] = {}
_magnet_counter = 0
_last_added_magnet: str = ""

# Acumulador de sugerencias TMDB para el frontend — modo Torrent
_tmdb_cards: list[dict] = []
_tmdb_seen_ids: set[int] = set()
_tmdb_last_query_idx: int = 0
_tmdb_downloaded_idx: int | None = None

# Acumulador de sugerencias TMDB para el frontend — modo eMule
_emule_tmdb_cards: list[dict] = []
_emule_tmdb_seen_ids: set[int] = set()
_emule_tmdb_last_query_idx: int = 0
_emule_tmdb_downloaded_idx: int | None = None

# ── Herramientas (independientes del proveedor) ────────────────────────────────
def _tmdb_query(query: str) -> str | None:
    """Consulta TMDB directamente. Devuelve resultado formateado o None si falla."""
    tmdb_key = cfg.get("tmdb_api_key", "").strip()
    if not tmdb_key:
        return None
    params = urllib.parse.urlencode({"query": query, "page": 1})
    url = f"https://api.themoviedb.org/3/search/multi?api_key={tmdb_key}&{params}"
    try:
        with urllib.request.urlopen(url, timeout=5) as resp:
            data = json.loads(resp.read().decode())
    except Exception:
        return None
    items = [r for r in data.get("results", []) if r.get("media_type") in ("movie", "tv")]
    if not items:
        return None
    items.sort(key=lambda x: x.get("popularity", 0), reverse=True)
    # Marcar el índice de inicio de esta query ANTES de añadir sus cards
    global _tmdb_last_query_idx
    _tmdb_last_query_idx = len(_tmdb_cards)
    # Acumular top 3 para la UI, deduplicando por ID TMDB
    for item in items[:3]:
        tid = item.get("id")
        if tid and tid not in _tmdb_seen_ids:
            _tmdb_seen_ids.add(tid)
            date = item.get("release_date") or item.get("first_air_date", "")
            _tmdb_cards.append({
                "title":  item.get("title") or item.get("name", ""),
                "year":   date[:4] if date else "?",
                "poster": item.get("poster_path"),
                "type":   item.get("media_type"),
            })
    # Devolver solo el top 1 a la IA
    lines = []
    for item in items[:1]:
        original = item.get("original_title") or item.get("original_name", "")
        date     = item.get("release_date") or item.get("first_air_date", "")
        year     = date[:4] if date else "?"
        mtype    = "movie" if item["media_type"] == "movie" else "tv"
        lines.append(f"{original} ({year}) [{mtype}]")
    return "\n".join(lines)

def lookup_title(query: str) -> str:
    """Fallback: Gemini llama esto si necesita buscar con una query distinta."""
    result = _tmdb_query(query)
    if not result:
        return "Sin resultados en TMDB."
    # Añadir el título en español si difiere — necesario para búsquedas en castellano
    es = _emule_lookup_title(query)
    m = re.search(r"Título en español: (.+)", es)
    if m:
        result += f"\nTítulo en español: {m.group(1)}"
    return result

def _emule_lookup_title(query: str) -> str:
    """Como lookup_title pero también devuelve el título en español si es distinto."""
    tmdb_key = cfg.get("tmdb_api_key", "").strip()
    if not tmdb_key:
        return "Sin resultados en TMDB."
    params = urllib.parse.urlencode({"query": query, "page": 1, "language": "es-ES"})
    url = f"https://api.themoviedb.org/3/search/multi?api_key={tmdb_key}&{params}"
    try:
        with urllib.request.urlopen(url, timeout=5) as resp:
            data = json.loads(resp.read().decode())
    except Exception:
        return "Sin resultados en TMDB."
    items = [r for r in data.get("results", []) if r.get("media_type") in ("movie", "tv")]
    if not items:
        return "Sin resultados en TMDB."
    items.sort(key=lambda x: x.get("popularity", 0), reverse=True)
    item = items[0]
    original = item.get("original_title") or item.get("original_name", "")
    title_es = item.get("title") or item.get("name", "")
    date = item.get("release_date") or item.get("first_air_date", "")
    year = date[:4] if date else "?"
    mtype = "movie" if item["media_type"] == "movie" else "tv"
    result = f"{original} ({year}) [{mtype}]"
    if title_es and title_es.lower() != original.lower():
        result += f"\nTítulo en español: {title_es}"
    return result

# Marcadores de doblaje portugués/brasileño — nunca sirven para castellano
_PT_MARKERS = ("dublado", "dual áudio", "dual audio", "pt-br", "legendado", "nacional")

def search_torrents(query: str, source: str = "all") -> str:
    global _magnet_counter
    print(f"  [Torrent] Buscando '{query}' (source={source})...", flush=True)
    cmd = [sys.executable, str(BASE / "torr.py"), "search", query, "--source", source]
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=BASE)
    raw = (r.stdout or r.stderr or "").strip()
    try:
        data = json.loads(raw)
    except Exception:
        return raw[:300] if raw else "Sin resultados."
    if isinstance(data, dict):
        return data.get("error", str(data))[:200]
    if not data:
        return "Sin resultados válidos."
    lines = []
    for item in data:
        magnet = item.get("magnet", "")
        if not magnet:
            continue
        title_lower = item.get("title", "").lower()
        if any(kw in title_lower for kw in _ADULT_KEYWORDS):
            continue
        # En bitsearch (castellano) descartar doblajes portugueses, que se cuelan
        # con "Dual Áudio"/"Dublado" y no llevan pista en español de España
        if source == "bitsearch" and any(kw in title_lower for kw in _PT_MARKERS):
            continue
        size_gb = _parse_size_gb(item.get("size", ""))
        if size_gb > 5.0:
            continue
        idx = _magnet_counter
        _magnet_store[idx] = magnet
        _magnet_counter += 1
        quality = item.get('quality', '?')
        typ     = item.get('type', '').strip()
        qual_str = f"{quality} {typ}".strip()
        lines.append(
            f"[{idx}] {item.get('title','?')} | {qual_str} | {item.get('size','?')} | {item.get('seeders',0)}s | {item.get('source','?')}"
        )
    print(f"  [Torrent] {len(lines)} resultados válidos", flush=True)
    return "\n".join(lines[:15]) if lines else "Sin resultados válidos."

def add_torrent(result_id: int, category: str = "") -> str:
    global _last_added_magnet, _tmdb_downloaded_idx
    magnet = _magnet_store.get(int(result_id))
    if not magnet:
        return "Error: ID no válido. Busca primero."
    cmd = [sys.executable, str(BASE / "torr.py"), "add", magnet]
    if category:
        cmd += ["--category", category]
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=BASE)
    try:
        out = json.loads(r.stdout or "{}")
        if out.get("success"):
            _last_added_magnet = magnet
            _tmdb_downloaded_idx = _tmdb_last_query_idx
            return "OK"
        return f"Error: {out.get('error', r.stdout[:100])}"
    except Exception:
        if r.returncode == 0:
            _last_added_magnet = magnet
            _tmdb_downloaded_idx = _tmdb_last_query_idx
            return "OK"
        return (r.stdout or r.stderr or "")[:100]

def _parse_size_gb(size_str: str) -> float:
    try:
        s = size_str.strip().upper().replace("GIB", "GB").replace("MIB", "MB")
        if "GB" in s:
            return float(s.replace("GB", "").strip())
        if "MB" in s:
            return float(s.replace("MB", "").strip()) / 1024
    except Exception:
        pass
    return 0.0

_TMDB_STOP = {
    # artículos y preposiciones
    "el","la","los","las","un","una","de","del","en","y","a","que","se","es","por",
    "the","of","an","in","to","and","is","it","its","at",
    # ordinales y demostrativos — nunca son títulos de películas
    "primera","primero","segundo","segunda","tercera","tercero","ultima","ultimo",
    "ese","esa","eso","este","esta","esto","esas","esos","estos","estas",
}

def _tmdb_hint_plausible(user_msg: str, tmdb_result: str) -> bool:
    """True si al menos una palabra significativa del mensaje aparece en el título TMDB."""
    title = re.sub(r'\s*\(\d{4}\)\s*\[.*?\]\s*$', '', tmdb_result).strip().lower()
    user_words = {w for w in re.findall(r'\w+', user_msg.lower()) if w not in _TMDB_STOP and len(w) > 2}
    title_words = {w for w in re.findall(r'\w+', title)           if w not in _TMDB_STOP and len(w) > 2}
    return bool(user_words & title_words)

def _emule_tmdb_query(query: str) -> str | None:
    """Igual que _tmdb_query pero acumula en los globals de eMule."""
    tmdb_key = cfg.get("tmdb_api_key", "").strip()
    if not tmdb_key:
        return None
    params = urllib.parse.urlencode({"query": query, "page": 1})
    url = f"https://api.themoviedb.org/3/search/multi?api_key={tmdb_key}&{params}"
    try:
        with urllib.request.urlopen(url, timeout=5) as resp:
            data = json.loads(resp.read().decode())
    except Exception:
        return None
    items = [r for r in data.get("results", []) if r.get("media_type") in ("movie", "tv")]
    if not items:
        return None
    items.sort(key=lambda x: x.get("popularity", 0), reverse=True)
    global _emule_tmdb_last_query_idx
    _emule_tmdb_last_query_idx = len(_emule_tmdb_cards)
    for item in items[:3]:
        tid = item.get("id")
        if tid and tid not in _emule_tmdb_seen_ids:
            _emule_tmdb_seen_ids.add(tid)
            date = item.get("release_date") or item.get("first_air_date", "")
            _emule_tmdb_cards.append({
                "title":  item.get("title") or item.get("name", ""),
                "year":   date[:4] if date else "?",
                "poster": item.get("poster_path"),
                "type":   item.get("media_type"),
            })
    lines = []
    for item in items[:1]:
        original = item.get("original_title") or item.get("original_name", "")
        date     = item.get("release_date") or item.get("first_air_date", "")
        year     = date[:4] if date else "?"
        mtype    = "movie" if item["media_type"] == "movie" else "tv"
        lines.append(f"{original} ({year}) [{mtype}]")
    return "\n".join(lines)


_ADULT_KEYWORDS = {
    "brazzers", "bangbros", "naughty america", "reality kings", "mofos",
    "teamskeet", "blacked", "tushy", "vixen", "wicked pictures", "kink.com",
    "geishakyd", "slutty", "creampie", "hardcore", "xxx", "pornhub",
    "cumlouder", "wankitnow", "passion-hd", "twistys", "digitalplayground",
    # basura habitual en la red eMule — filtrado obligatorio
    "jailbait", "lolita", "preteen", "pthc", "incest", "year old",
}

_available_functions = {
    "lookup_title":    lookup_title,
    "search_torrents": search_torrents,
    "add_torrent":     add_torrent,
}

# ── eMule — estado y herramientas ─────────────────────────────────────────────
_hs_user = cfg.get("hispashare_user", "").strip()
_hs_pass = cfg.get("hispashare_pass", "").strip()
_amule   = aMuleClient(
    host=cfg.get("amule_host", "192.168.1.132"),
    port=cfg.get("amule_port", "4711"),
    password=cfg.get("amule_pass", ""),
)

_ed2k_store: dict[int, str] = {}
_ed2k_counter  = 0
_last_added_ed2k: str = ""   # ed2k link o hash:XXXX para resultados de red

_net_store: dict[int, str] = {}   # idx → hash de búsqueda en red
_net_counter = 0


def search_hispashare(query: str) -> str:
    global _ed2k_counter
    if not _hs_user or not _hs_pass:
        return "Error: configura hispashare_user y hispashare_pass en config.json."
    print(f"  [eMule/HispaShare] Buscando '{query}'...", flush=True)
    titles = _hs.search(_hs_user, _hs_pass, query)
    print(f"  [eMule/HispaShare] {len(titles)} títulos", flush=True)
    if not titles:
        return "Sin resultados en HispaShare."
    if isinstance(titles[0], dict) and "error" in titles[0]:
        return titles[0]["error"]
    lines: list[str] = []
    for t in titles[:4]:
        links = _hs.get_links(_hs_user, _hs_pass, t["url"])
        for lnk in links[:4]:
            ed2k = lnk.get("url", "")
            if not ed2k:
                continue
            idx = _ed2k_counter
            _ed2k_store[idx] = ed2k
            _ed2k_counter += 1
            dl = lnk.get("downloads", "?")
            sz = lnk.get("size", "?")
            lines.append(f"[{idx}] {lnk['title']} | {sz} | {dl} descargas")
        if len(lines) >= 8:
            break
    return "\n".join(lines[:8]) if lines else "Sin enlaces ed2k encontrados."


def add_ed2k(result_id: int) -> str:
    global _last_added_ed2k, _emule_tmdb_downloaded_idx
    ed2k = _ed2k_store.get(int(result_id))
    if not ed2k:
        return "Error: ID no válido. Busca primero con search_hispashare."
    result = _amule.add_link(ed2k)
    if result.get("success"):
        _last_added_ed2k = ed2k
        _emule_tmdb_downloaded_idx = _emule_tmdb_last_query_idx
        return "OK"
    return f"Error: {result.get('error', 'No se pudo añadir a aMule.')}"


def verify_sources(result_id: int) -> str:
    """Comprueba en la red Kad cuántas fuentes reales tiene ahora un resultado de HispaShare."""
    ed2k = _ed2k_store.get(int(result_id))
    if not ed2k:
        return "Error: ID no válido. Busca primero con search_hispashare."
    # ed2k://|file|<nombre>|<tamaño>|<hash>|/
    parts = ed2k.split("|")
    if len(parts) < 5 or not re.fullmatch(r"[0-9A-Fa-f]{32}", parts[4]):
        return "Error: enlace ed2k mal formado, no se puede verificar."
    name, file_hash = parts[2], parts[4].upper()
    # Palabras distintivas: descartar tags de webs y términos de release que
    # ensucian la búsqueda (las 3 primeras palabras suelen ser "www.X.com").
    _JUNK = {"www", "com", "net", "org", "info", "divx", "dvdrip", "bdrip",
             "hdrip", "webrip", "xvid", "x264", "x265", "h264", "h265",
             "720p", "1080p", "spanish", "english", "castellano", "dual",
             "esp", "eng", "spa", "avi", "mkv", "mp4", "por", "subs"}
    words = [w for w in re.findall(r"[A-Za-zÀ-ÿ0-9]{3,}", name)
             if w.lower() not in _JUNK]
    query = " ".join(words[:3])
    if not query:
        return "Error: no se pudo extraer una query del nombre del archivo."
    print(f"  [eMule/Verify] Buscando fuentes de '{name[:60]}' en Kad...", flush=True)
    results = _amule.search_network(query, wait_seconds=20)
    for r in results:
        if r["hash"] == file_hash:
            return f"{r['sources']} fuentes activas ahora mismo para ese archivo exacto."
    return ("No confirmado: el archivo no apareció en la búsqueda Kad. Puede que nadie "
            "lo comparta o que no esté indexado por esas palabras. Trátalo como arriesgado, "
            "no como muerto: si es el mejor candidato (≥2000 descargas históricas), "
            "ofrécelo al usuario avisando de que podría ir lento o no arrancar.")


def search_emule_network(query: str) -> str:
    """Busca en la red eMule/Kad. Devuelve resultados con fuentes en tiempo real."""
    global _net_counter
    print(f"  [eMule/Red] Buscando '{query}' en Kad (20s)...", flush=True)
    results = _amule.search_network(query, wait_seconds=20)
    results = [r for r in results
               if not any(kw in r["title"].lower() for kw in _ADULT_KEYWORDS)]
    if not results:
        return ("Sin resultados en la red eMule. Si la query llevaba palabras como "
                "'dual', 'castellano', 'español' o el año, repite SOLO con el título.")
    # Kad devuelve en orden arbitrario — priorizar lo que de verdad se comparte
    results.sort(key=lambda r: r["sources"], reverse=True)
    lines: list[str] = []
    for r in results[:12]:
        idx = _net_counter
        _net_store[idx] = r["hash"]
        _net_counter += 1
        lines.append(f"[{idx}] {r['title']} | {r['size']} | {r['sources']} fuentes")
    return "\n".join(lines)


def download_from_network(result_id: int) -> str:
    """Descarga un resultado de la búsqueda de red eMule por su ID."""
    global _last_added_ed2k, _emule_tmdb_downloaded_idx
    file_hash = _net_store.get(int(result_id))
    if not file_hash:
        return "Error: ID no válido. Busca primero con search_emule_network."
    result = _amule.download_result(file_hash)
    if result.get("success"):
        _last_added_ed2k = file_hash          # hash directo, cancel_link lo acepta
        _emule_tmdb_downloaded_idx = _emule_tmdb_last_query_idx
        return "OK"
    return f"Error: {result.get('error', 'No se pudo añadir a aMule.')}"


_emule_available_functions = {
    "lookup_title":          _emule_lookup_title,
    "search_hispashare":     search_hispashare,
    "verify_sources":        verify_sources,
    "add_ed2k":              add_ed2k,
    "search_emule_network":  search_emule_network,
    "download_from_network": download_from_network,
}

# ── Gemini ─────────────────────────────────────────────────────────────────────
_gemini_tool_def = types.Tool(function_declarations=[
    types.FunctionDeclaration(
        name="lookup_title",
        description="Obtiene el título original en inglés y el año desde TMDB.",
        parameters=types.Schema(type=types.Type.OBJECT,
            properties={"query": types.Schema(type=types.Type.STRING)}, required=["query"])
    ),
    types.FunctionDeclaration(
        name="search_torrents",
        description="Busca torrents. Devuelve lista con ID numérico, título, calidad, tamaño y seeders. source: 'tpb', 'yts', 'all', o 'bitsearch' (indexador DHT — usar SOLO cuando el usuario pide castellano/español/dual).",
        parameters=types.Schema(type=types.Type.OBJECT,
            properties={"query": types.Schema(type=types.Type.STRING), "source": types.Schema(type=types.Type.STRING)},
            required=["query"])
    ),
    types.FunctionDeclaration(
        name="add_torrent",
        description="Añade el torrent elegido. result_id es el número [X] del resultado de search_torrents.",
        parameters=types.Schema(type=types.Type.OBJECT,
            properties={"result_id": types.Schema(type=types.Type.INTEGER), "category": types.Schema(type=types.Type.STRING)},
            required=["result_id"])
    ),
])

_gemini_config = types.GenerateContentConfig(
    system_instruction=GEMINI_PROMPT,
    tools=[_gemini_tool_def],
)

_emule_gemini_tool_def = types.Tool(function_declarations=[
    types.FunctionDeclaration(
        name="lookup_title",
        description="Obtiene el título original en inglés y el año desde TMDB.",
        parameters=types.Schema(type=types.Type.OBJECT,
            properties={"query": types.Schema(type=types.Type.STRING)}, required=["query"])
    ),
    types.FunctionDeclaration(
        name="search_hispashare",
        description="Busca en HispaShare.org. Devuelve lista numerada con ID, nombre de archivo, tamaño y descargas.",
        parameters=types.Schema(type=types.Type.OBJECT,
            properties={"query": types.Schema(type=types.Type.STRING)}, required=["query"])
    ),
    types.FunctionDeclaration(
        name="verify_sources",
        description="Comprueba en la red Kad cuántas fuentes REALES tiene ahora mismo un resultado de search_hispashare (tarda ~20s). Llamar SIEMPRE antes de add_ed2k: las descargas históricas de HispaShare no garantizan que alguien comparta el archivo hoy.",
        parameters=types.Schema(type=types.Type.OBJECT,
            properties={"result_id": types.Schema(type=types.Type.INTEGER)}, required=["result_id"])
    ),
    types.FunctionDeclaration(
        name="add_ed2k",
        description="Añade el enlace ed2k elegido a aMule. result_id es el número [X] de search_hispashare. Verifica antes con verify_sources.",
        parameters=types.Schema(type=types.Type.OBJECT,
            properties={"result_id": types.Schema(type=types.Type.INTEGER)}, required=["result_id"])
    ),
    types.FunctionDeclaration(
        name="search_emule_network",
        description="Busca directamente en la red eMule/Kad. Tarda ~20s pero devuelve fuentes en tiempo real (no histórico). Usar como alternativa a search_hispashare cuando HispaShare no da buenos resultados.",
        parameters=types.Schema(type=types.Type.OBJECT,
            properties={"query": types.Schema(type=types.Type.STRING)}, required=["query"])
    ),
    types.FunctionDeclaration(
        name="download_from_network",
        description="Descarga un resultado de search_emule_network. result_id es el número [X] de ese resultado.",
        parameters=types.Schema(type=types.Type.OBJECT,
            properties={"result_id": types.Schema(type=types.Type.INTEGER)}, required=["result_id"])
    ),
])

_emule_gemini_config = types.GenerateContentConfig(
    system_instruction=GEMINI_EMULE_PROMPT,
    tools=[_emule_gemini_tool_def],
)

# Modelos en orden de preferencia (más cuota primero).
# Verificar IDs exactos en Google AI Studio si alguno falla con "model not found".
_GEMINI_MODELS = [
    "gemini-3.1-flash-lite",  # ~500 RPD
    "gemini-2.5-flash",       # ~20 RPD
    "gemini-2.5-flash-lite",  # ~20 RPD
]
_gemini_clients = [genai.Client(api_key=k) for k in _gemini_keys]
_gemini_model_idx = 0
_gemini_model_exhausted_on: dict[int, datetime.date] = {}


def _gemini_current_model() -> str:
    return _GEMINI_MODELS[_gemini_model_idx]

def _is_model_available(idx: int) -> bool:
    exhausted_on = _gemini_model_exhausted_on.get(idx)
    return exhausted_on is None or datetime.date.today() > exhausted_on

def _new_gemini_chat():
    return _gemini_clients[0].chats.create(model=_gemini_current_model(), config=_gemini_config)

def _new_emule_gemini_chat():
    return _gemini_clients[0].chats.create(model=_gemini_current_model(), config=_emule_gemini_config)

_gemini_chat      = _new_gemini_chat()       if _gemini_keys else None
_emule_gemini_chat = _new_emule_gemini_chat() if _gemini_keys else None

def _maybe_reset_to_primary():
    """Si es un nuevo día UTC y el modelo primario volvió a tener cuota, vuelve a él."""
    global _gemini_model_idx, _gemini_chat
    if _gemini_model_idx != 0 and _is_model_available(0):
        _gemini_model_idx = 0
        _gemini_chat = _new_gemini_chat()
        print(f"  [Gemini] Nuevo día — volviendo a {_gemini_current_model()}", flush=True)

def _gemini_send(msg: str) -> str:
    _counter_increment()
    response = _gemini_chat.send_message(msg)
    while True:
        fn_calls = [p for p in response.candidates[0].content.parts
                    if p.function_call is not None and p.function_call.name]
        if not fn_calls:
            break
        fn_responses = []
        for part in fn_calls:
            fc = part.function_call
            try:
                result = _available_functions[fc.name](**dict(fc.args))
            except Exception as e:
                result = f"Error: {e}"
            fn_responses.append(types.Part.from_function_response(name=fc.name, response={"result": result}))
        _counter_increment()
        response = _gemini_chat.send_message(fn_responses)
    text_parts = [p.text for p in response.candidates[0].content.parts if hasattr(p, "text") and p.text]
    return "\n".join(text_parts) or "Sin respuesta"

def _rotate_gemini(_e: Exception) -> bool:
    global _gemini_model_idx, _gemini_chat
    print(f"  [Gemini/{_gemini_current_model()}] Cuota agotada", flush=True)
    _gemini_model_exhausted_on[_gemini_model_idx] = datetime.date.today()
    for i in range(1, len(_GEMINI_MODELS)):
        candidate = (_gemini_model_idx + i) % len(_GEMINI_MODELS)
        if _is_model_available(candidate):
            _gemini_model_idx = candidate
            _gemini_chat = _new_gemini_chat()
            print(f"  [Gemini] Rotando → {_gemini_current_model()}", flush=True)
            return True
    return False

# ── Groq (opcional) ────────────────────────────────────────────────────────────
_groq_tool_def = [
    {"type": "function", "function": {
        "name": "lookup_title",
        "description": "Busca en TMDB el título original en inglés y el año. Llama siempre antes de search_torrents.",
        "parameters": {"type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"]}
    }},
    {"type": "function", "function": {
        "name": "search_torrents",
        "description": "Busca torrents. source: 'tpb', 'yts', 'all' o 'bitsearch' (solo para castellano/dual). Devuelve lista con ID, título, calidad, tamaño y seeders.",
        "parameters": {"type": "object", "properties": {"query": {"type": "string"}, "source": {"type": "string"}}, "required": ["query"]}
    }},
    {"type": "function", "function": {
        "name": "add_torrent",
        "description": "Añade el torrent. result_id es el número [X] de search_torrents.",
        "parameters": {"type": "object", "properties": {"result_id": {"type": "integer"}, "category": {"type": "string"}}, "required": ["result_id"]}
    }},
]

# ── Groq habilitado/deshabilitado ─────────────────────────────────────────────
# Para reactivar Groq como fallback, cambia este valor a True.
GROQ_ENABLED = False

_groq_clients = []
_groq_key_idx  = 0
_groq_exhausted: set[int] = set()
_groq_history:  list[dict] = []

if GROQ_ENABLED and _groq_keys:
    try:
        from groq import Groq as _GroqClient
        _groq_clients = [_GroqClient(api_key=k) for k in _groq_keys]
        print(f"  [Groq] {len(_groq_clients)} key(s) configuradas como fallback", flush=True)
    except ImportError:
        print("  [Info] paquete groq no instalado — fallback desactivado", flush=True)

def _init_groq_history():
    global _groq_history
    _groq_history = [{"role": "system", "content": GROQ_PROMPT}]

_init_groq_history()

def _groq_send(msg: str) -> str:
    client = _groq_clients[_groq_key_idx]
    for attempt in range(3):
        _init_groq_history()
        _groq_history.append({"role": "user", "content": msg})
        try:
            while True:
                response = client.chat.completions.create(
                    model="llama-3.3-70b-versatile",
                    messages=_groq_history,
                    tools=_groq_tool_def,
                    tool_choice="auto",
                    max_tokens=2048,
                )
                message = response.choices[0].message
                assistant_entry: dict = {"role": "assistant", "content": message.content}
                if message.tool_calls:
                    assistant_entry["tool_calls"] = [
                        {"id": tc.id, "type": "function",
                         "function": {"name": tc.function.name, "arguments": tc.function.arguments}}
                        for tc in message.tool_calls
                    ]
                _groq_history.append(assistant_entry)

                if not message.tool_calls:
                    return message.content or "Sin respuesta"

                for tc in message.tool_calls:
                    func_name = tc.function.name
                    try:
                        func_args = json.loads(tc.function.arguments)
                        result = _available_functions[func_name](**func_args)
                    except Exception as e:
                        result = f"Error: {e}"
                    _groq_history.append({"role": "tool", "tool_call_id": tc.id, "content": str(result)})
        except Exception as e:
            if "tool_use_failed" in str(e).lower() and attempt < 2:
                print(f"  [Groq] tool_use_failed, reintento {attempt + 2}/3", flush=True)
                time.sleep(2)
                continue
            raise

def _rotate_groq(e: Exception) -> bool:
    global _groq_key_idx
    print(f"  [Groq key #{_groq_key_idx + 1}] {str(e)[:150]}", flush=True)
    _groq_exhausted.add(_groq_key_idx)
    for i in range(1, len(_groq_keys)):
        candidate = (_groq_key_idx + i) % len(_groq_keys)
        if candidate not in _groq_exhausted:
            _groq_key_idx = candidate
            _init_groq_history()
            remaining = len(_groq_keys) - len(_groq_exhausted)
            print(f"  [Rotación Groq] → key #{_groq_key_idx + 1} ({remaining} disponibles)", flush=True)
            return True
    _groq_exhausted.clear()
    return False

# ── Estado global ──────────────────────────────────────────────────────────────
_provider      = "gemini" if _gemini_keys else "groq"
_turn_count    = 0
_emule_turns   = 0
MAX_TURNS      = 8

def _is_daily_quota(e: Exception) -> bool:
    """Cuota diaria agotada en esta key — rotar a otra."""
    msg = str(e).lower()
    return any(kw in msg for kw in (
        "exceeded your current quota",
        "quota exceeded",
        "billing",
        "check plan",
    ))

def _is_rpm_limit(e: Exception) -> bool:
    """Límite de peticiones por minuto — esperar y reintentar la misma key."""
    msg = str(e).lower()
    return (
        "429" in msg or "resource_exhausted" in msg or
        "rate_limit" in msg or "rate limit" in msg or
        "too many requests" in msg
    ) and not _is_daily_quota(e)

def _is_broken_chat(e: Exception) -> bool:
    """Chat de Gemini en estado roto (function call sin respuesta)."""
    return "function response turn" in str(e).lower()

def _reset_state():
    global _provider, _turn_count, _gemini_model_idx, _groq_key_idx, _gemini_chat, _last_added_magnet
    _gemini_model_exhausted_on.clear()
    _groq_exhausted.clear()
    _gemini_model_idx  = 0
    _groq_key_idx      = 0
    _provider          = "gemini" if _gemini_keys else "groq"
    _turn_count        = 0
    _last_added_magnet = ""
    if _gemini_keys:
        _gemini_chat = _new_gemini_chat()
    _init_groq_history()

def _reset_emule_state():
    global _emule_turns, _emule_gemini_chat, _last_added_ed2k
    _emule_turns      = 0
    _last_added_ed2k  = ""
    if _gemini_keys:
        _emule_gemini_chat = _new_emule_gemini_chat()

def _emule_gemini_send(msg: str) -> str:
    _counter_increment()
    response = _emule_gemini_chat.send_message(msg)
    while True:
        fn_calls = [p for p in response.candidates[0].content.parts
                    if p.function_call is not None and p.function_call.name]
        if not fn_calls:
            break
        fn_responses = []
        for part in fn_calls:
            fc = part.function_call
            try:
                result = _emule_available_functions[fc.name](**dict(fc.args))
            except Exception as e:
                result = f"Error: {e}"
            fn_responses.append(types.Part.from_function_response(name=fc.name, response={"result": result}))
        _counter_increment()
        response = _emule_gemini_chat.send_message(fn_responses)
    text_parts = [p.text for p in response.candidates[0].content.parts if hasattr(p, "text") and p.text]
    return "\n".join(text_parts) or "Sin respuesta"


def _process_emule_message(msg: str) -> dict:
    global _emule_turns, _emule_gemini_chat, _emule_tmdb_downloaded_idx

    _emule_turns += 1
    if _emule_turns >= MAX_TURNS:
        if _gemini_keys:
            _emule_gemini_chat = _new_emule_gemini_chat()
        _emule_turns = 0

    _emule_tmdb_cards.clear()
    _emule_tmdb_seen_ids.clear()
    _emule_tmdb_downloaded_idx = None

    ai_msg = msg

    prev_ed2k   = _last_added_ed2k
    rpm_retries = 0
    rotations   = 0
    max_rot     = len(_gemini_clients)

    while rotations <= max_rot:
        try:
            text       = _emule_gemini_send(ai_msg)
            downloaded = bool(_last_added_ed2k and _last_added_ed2k != prev_ed2k)
            return {
                "response":        text,
                "downloaded":      downloaded,
                "tmdb":            list(_emule_tmdb_cards) if _emule_tmdb_cards else None,
                "tmdb_downloaded": _emule_tmdb_downloaded_idx,
                "remaining":       _counter_remaining(),
                "limit":           _GEMINI_DAILY_LIMIT,
            }
        except Exception as e:
            print(f"  [eMule/Gemini] Error: {str(e)[:250]}", flush=True)
            if _is_broken_chat(e):
                _emule_gemini_chat = _new_emule_gemini_chat()
                _emule_turns = 0
                rotations += 1
                continue
            if _is_rpm_limit(e):
                if rpm_retries < 3:
                    rpm_retries += 1
                    print(f"  [eMule] RPM limit, esperando 20s... ({rpm_retries}/3)", flush=True)
                    time.sleep(20)
                    continue
                return {"error": "La API está saturada ahora mismo. Espera un par de minutos.", "downloaded": False}
            if not _is_daily_quota(e):
                return {"error": f"Error de Gemini: {e}", "downloaded": False}
            rpm_retries = 0
            time.sleep(3)
            rotated = _rotate_gemini(e)
            if rotated:
                _emule_gemini_chat = _new_emule_gemini_chat()
                rotations += 1
                continue
            return {"error": "Todas las APIs están agotadas por hoy. Los límites se resetean cada 24h.", "downloaded": False}

    return {"error": "Sin respuesta disponible.", "downloaded": False}


# ── qBittorrent — estado de descargas en vivo ─────────────────────────────────
import requests as _requests  # ya instalado (lo usa torr.py)

_QBIT_BASE = f"http://{cfg.get('qbit_host', 'localhost')}:{cfg.get('qbit_port', '8080')}/api/v2"
_qbit_session = None

# Estado de qBittorrent → (etiqueta en español, tipo para la UI)
_QBIT_STATES = {
    "downloading":        ("Descargando", "down"),
    "forcedDL":           ("Descargando", "down"),
    "metaDL":             ("Conectando", "down"),
    "allocating":         ("Preparando", "down"),
    "stalledDL":          ("Buscando fuentes", "stalled"),
    "queuedDL":           ("En cola", "queued"),
    "uploading":          ("Completado", "done"),
    "forcedUP":           ("Completado", "done"),
    "stalledUP":          ("Completado", "done"),
    "queuedUP":           ("Completado", "done"),
    "pausedUP":           ("Completado", "done"),
    "stoppedUP":          ("Completado", "done"),
    "pausedDL":           ("Pausado", "paused"),
    "stoppedDL":          ("Pausado", "paused"),
    "checkingDL":         ("Verificando", "check"),
    "checkingUP":         ("Verificando", "check"),
    "checkingResumeData": ("Verificando", "check"),
    "error":              ("Error", "error"),
    "missingFiles":       ("Archivos perdidos", "error"),
}


def _qbit_login():
    s = _requests.Session()
    try:
        r = s.post(
            f"{_QBIT_BASE}/auth/login",
            data={"username": cfg.get("qbit_user", ""), "password": cfg.get("qbit_pass", "")},
            timeout=4,
        )
        if r.text.strip() == "Ok.":
            return s
    except Exception:
        pass
    return None


def _qbit_request(method: str, path: str, **kwargs):
    """GET/POST contra la API de qBittorrent reutilizando sesión; relogin si caduca."""
    global _qbit_session
    for _ in range(2):
        if _qbit_session is None:
            _qbit_session = _qbit_login()
            if _qbit_session is None:
                return None
        try:
            r = _qbit_session.request(method, f"{_QBIT_BASE}/{path}", timeout=4, **kwargs)
            if r.status_code == 403:
                _qbit_session = None
                continue
            r.raise_for_status()
            return r
        except Exception:
            _qbit_session = None
    return None


@app.route("/downloads")
def downloads():
    items, active = [], 0
    qbit_error = None

    r = _qbit_request("GET", "torrents/info", params={"sort": "added_on", "reverse": "true", "limit": "20"})
    if r is None:
        qbit_error = "No se pudo conectar con qBittorrent."
    else:
        try:
            torrents = r.json()
        except Exception:
            torrents, qbit_error = [], "Respuesta inesperada de qBittorrent."
        for t in torrents:
            label, kind = _QBIT_STATES.get(t.get("state", ""), (t.get("state", "?"), "down"))
            if kind in ("down", "stalled", "queued", "check"):
                active += 1
            items.append({
                "hash":     t.get("hash", ""),
                "name":     t.get("name", ""),
                "progress": round(float(t.get("progress", 0)) * 100, 1),
                "size":     int(t.get("size", 0)),
                "dlspeed":  int(t.get("dlspeed", 0)),
                "eta":      int(t.get("eta", -1)),
                "state":    label,
                "kind":     kind,
                "category": t.get("category", ""),
            })

    try:
        amule_items = _amule.list_downloads()
    except Exception:
        amule_items = []
    for it in amule_items:
        if it["kind"] in ("down", "stalled"):
            active += 1

    return jsonify({"items": items, "amule": amule_items, "active": active, "qbit_error": qbit_error})


@app.route("/downloads/delete", methods=["POST"])
def downloads_delete():
    h = ((request.json or {}).get("hash") or "").strip()
    if re.fullmatch(r"[a-fA-F0-9]{40}", h):
        r = _qbit_request("POST", "torrents/delete", data={"hashes": h.lower(), "deleteFiles": "true"})
        if r is None:
            return jsonify({"error": "No se pudo conectar con qBittorrent."}), 502
        return jsonify({"ok": True})
    if re.fullmatch(r"[a-fA-F0-9]{32}", h):
        result = _amule.cancel_link(h)
        if result.get("success"):
            return jsonify({"ok": True})
        return jsonify({"error": result.get("error", "aMule no respondió.")}), 502
    return jsonify({"error": "Hash no válido."}), 400


# ── Seguridad: por ngrok (internet) solo se permite el webhook de Alexa ───────
# ngrok añade X-Forwarded-For a las peticiones que entran por el túnel.
# El tráfico directo de LAN/Tailscale al puerto 5000 no lleva esa cabecera.
@app.before_request
def _block_public_access():
    if request.headers.get("X-Forwarded-For") and request.path != "/webhook":
        return jsonify({"error": "Forbidden"}), 403


# ── Rutas ──────────────────────────────────────────────────────────────────────
@app.route("/")
@app.route("/cine")
def index():
    return render_template("cine.html")


@app.route("/basic")
def basic():
    return render_template("index.html")

@app.route("/status")
def status():
    return jsonify({"provider": _provider, "remaining": _counter_remaining(), "limit": _GEMINI_DAILY_LIMIT})

_SWITCH_COMMANDS = {
    "gemini": ("gemini", "usa gemini", "usar gemini", "cambiar a gemini", "cambia a gemini"),
    "groq":   ("groq",   "usa groq",   "usar groq",   "cambiar a groq",   "cambia a groq"),
}

def _process_message(msg: str) -> dict:
    global _turn_count, _gemini_chat, _tmdb_downloaded_idx, _provider

    _turn_count += 1
    if _turn_count >= MAX_TURNS:
        if _provider == "gemini" and _gemini_keys:
            _gemini_chat = _new_gemini_chat()
        else:
            _init_groq_history()
        _turn_count = 0

    _tmdb_cards.clear()
    _tmdb_seen_ids.clear()
    _tmdb_downloaded_idx = None

    tmdb = _tmdb_query(msg)
    if tmdb and not _tmdb_hint_plausible(msg, tmdb):
        _tmdb_cards.clear()
        _tmdb_seen_ids.clear()
        tmdb = None
    ai_msg = f"TMDB:{tmdb}\n{msg}" if tmdb else msg

    prev_magnet   = _last_added_magnet
    rpm_retries   = 0
    rotations     = 0
    max_rotations = len(_gemini_clients) + len(_groq_clients)

    while rotations <= max_rotations:
        try:
            text       = _gemini_send(ai_msg) if _provider == "gemini" else _groq_send(ai_msg)
            downloaded = bool(_last_added_magnet and _last_added_magnet != prev_magnet)
            return {
                "response": text,
                "downloaded": downloaded,
                "tmdb": list(_tmdb_cards) if _tmdb_cards else None,
                "tmdb_downloaded": _tmdb_downloaded_idx,
                "remaining": _counter_remaining(),
                "limit": _GEMINI_DAILY_LIMIT,
            }
        except Exception as e:
            print(f"  [{_provider}] Error: {str(e)[:250]}", flush=True)
            if _is_broken_chat(e):
                print(f"  [{_provider}] Chat roto, reseteando y reintentando…", flush=True)
                _gemini_chat = _new_gemini_chat()
                _turn_count = 0
                rotations += 1
                continue
            if _is_rpm_limit(e):
                if rpm_retries < 3:
                    rpm_retries += 1
                    print(f"  [{_provider}] RPM limit, esperando 20s... ({rpm_retries}/3)", flush=True)
                    time.sleep(20)
                    continue
                return {"error": "La API está saturada ahora mismo. Espera un par de minutos.", "downloaded": False}
            if not _is_daily_quota(e):
                return {"error": f"Error de {_provider}: {e}", "downloaded": False}
            rpm_retries = 0
            time.sleep(3)
            rotated = _rotate_gemini(e) if _provider == "gemini" else _rotate_groq(e)
            if rotated:
                rotations += 1
                continue
            if _provider == "gemini" and _groq_clients:
                _provider = "groq"
                _init_groq_history()
                _turn_count = 0
                print("  [Fallback] Gemini agotado → Groq", flush=True)
                rotations += 1
                continue
            return {"error": "Todas las APIs están agotadas por hoy. Los límites se resetean cada 24h.", "downloaded": False}

    return {"error": "Sin respuesta disponible.", "downloaded": False}


@app.route("/chat", methods=["POST"])
def chat():
    global _provider, _gemini_chat
    msg = request.json.get("message", "").strip()
    if not msg:
        return jsonify({"error": "Mensaje vacío"}), 400

    if _provider == "gemini":
        _maybe_reset_to_primary()

    msg_lower = msg.lower()
    for target, triggers in _SWITCH_COMMANDS.items():
        if msg_lower in triggers:
            if target == "gemini" and not _gemini_keys:
                return jsonify({"response": "No hay claves de Gemini configuradas.", "downloaded": False})
            if target == "groq" and not _groq_clients:
                return jsonify({"response": "No hay claves de Groq configuradas.", "downloaded": False})
            _provider = target
            if target == "gemini":
                _gemini_chat = _new_gemini_chat()
            else:
                _init_groq_history()
            _turn_count = 0
            return jsonify({"response": f"Cambiado a {target.capitalize()}.", "downloaded": False})

    result = _process_message(msg)
    if "error" in result:
        code = 429 if result["error"].startswith(("La API", "Todas", "Sin respuesta")) else 500
        return jsonify(result), code
    return jsonify(result)


@app.route("/remove", methods=["POST"])
def remove():
    global _last_added_magnet
    if not _last_added_magnet:
        return jsonify({"error": "No hay descarga activa."}), 400
    cmd = [sys.executable, str(BASE / "torr.py"), "remove", _last_added_magnet]
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=BASE)
    if r.returncode == 0:
        _last_added_magnet = ""
        return jsonify({"ok": True})
    return jsonify({"error": (r.stdout or r.stderr or "Error desconocido")[:200]}), 500


@app.route("/reset", methods=["POST"])
def reset():
    _reset_state()
    return jsonify({"ok": True})


# ── Rutas eMule ────────────────────────────────────────────────────────────────
@app.route("/chat/emule", methods=["POST"])
def chat_emule():
    msg = request.json.get("message", "").strip()
    if not msg:
        return jsonify({"error": "Mensaje vacío"}), 400
    if not _gemini_keys:
        return jsonify({"error": "No hay claves de Gemini configuradas."}), 500
    result = _process_emule_message(msg)
    if "error" in result:
        code = 429 if result["error"].startswith(("La API", "Todas", "Sin respuesta")) else 500
        return jsonify(result), code
    return jsonify(result)


@app.route("/remove/emule", methods=["POST"])
def remove_emule():
    global _last_added_ed2k
    if not _last_added_ed2k:
        return jsonify({"error": "No hay descarga eMule activa."}), 400
    result = _amule.cancel_link(_last_added_ed2k)
    if result.get("success"):
        _last_added_ed2k = ""
        return jsonify({"ok": True})
    return jsonify({"error": result.get("error", "Error desconocido")}), 500


@app.route("/reset/emule", methods=["POST"])
def reset_emule():
    _reset_emule_state()
    return jsonify({"ok": True})


# ── Alexa Skill (JSON puro, sin SDK) ──────────────────────────────────────────
def _speech(text: str) -> str:
    return re.sub(r'[*`#\[\]]', '', (text or '')).replace('\n', '. ').strip()

def _alexa_thinking(body: dict):
    """Envía 'Un momento...' a Alexa antes de procesar, extendiendo el timeout de 8s."""
    try:
        sys_ctx  = body.get("context", {}).get("System", {})
        endpoint = sys_ctx.get("apiEndpoint", "")
        token    = sys_ctx.get("apiAccessToken", "")
        req_id   = body.get("request", {}).get("requestId", "")
        if not (endpoint and token and req_id):
            return
        payload = json.dumps({
            "header":    {"requestId": req_id},
            "directive": {"type": "VoicePlayer.Speak", "speech": "Un momento..."},
        }).encode()
        req = urllib.request.Request(
            f"{endpoint}/v1/directives",
            data=payload,
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
            method="POST",
        )
        urllib.request.urlopen(req, timeout=3)
    except Exception:
        pass

def _alexa_resp(text: str, end_session: bool = False, reprompt: str = "¿Qué más quieres?") -> dict:
    r: dict = {
        "version": "1.0",
        "response": {
            "outputSpeech": {"type": "PlainText", "text": text},
            "shouldEndSession": end_session,
        }
    }
    if not end_session:
        r["response"]["reprompt"] = {"outputSpeech": {"type": "PlainText", "text": reprompt}}
    return r

def _alexa_run(texto: str) -> dict:
    result = _process_message(texto)
    speech = _speech(result.get("response", "Sin respuesta."))
    return _alexa_resp(speech, end_session=bool(result.get("downloaded")))


@app.route("/webhook", methods=["POST"])
def webhook():
    body     = request.json or {}
    skill_id = cfg.get("alexa_skill_id", "")
    if skill_id:
        incoming = (body.get("session") or body.get("context") or {}).get("application", {}).get("applicationId", "")
        if incoming and incoming != skill_id:
            return jsonify({"error": "Unauthorized"}), 401

    req      = body.get("request", {})
    req_type = req.get("type", "")

    if req_type == "LaunchRequest":
        # Resetea el chat pero conserva _last_added_magnet por si el usuario quiere quitar
        global _gemini_chat, _turn_count
        if _gemini_keys:
            _gemini_chat = _new_gemini_chat()
        else:
            _init_groq_history()
        _turn_count = 0
        return jsonify(_alexa_resp("Hola. ¿Qué quieres descargar?", reprompt="Dime qué quieres descargar."))

    if req_type == "SessionEndedRequest":
        return jsonify({"version": "1.0", "response": {}})

    if req_type == "IntentRequest":
        intent = req.get("intent", {})
        name   = intent.get("name", "")

        if name == "RemoveIntent":
            if _last_added_magnet:
                cmd = [sys.executable, str(BASE / "torr.py"), "remove", _last_added_magnet]
                r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=BASE)
                if r.returncode == 0:
                    return jsonify(_alexa_resp("Listo, descarga eliminada.", end_session=True))
                return jsonify(_alexa_resp("No pude eliminarla. Inténtalo desde la app.", end_session=True))
            return jsonify(_alexa_resp("No hay ninguna descarga reciente que eliminar.", end_session=True))

        if name in ("AMAZON.StopIntent", "AMAZON.CancelIntent"):
            _reset_state()
            return jsonify(_alexa_resp("De acuerdo, hasta luego.", end_session=True))

        if name in ("AMAZON.YesIntent", "AMAZON.NoIntent"):
            texto = "sí" if name == "AMAZON.YesIntent" else "no"
            _alexa_thinking(body)
            return jsonify(_alexa_run(texto))

        if name == "ChatIntent":
            texto = (intent.get("slots", {}).get("Texto", {}).get("value") or "").strip()
            if not texto:
                return jsonify(_alexa_resp("No entendí qué quieres descargar.", end_session=False))
            _alexa_thinking(body)
            return jsonify(_alexa_run(texto))

    return jsonify(_alexa_resp("No he entendido eso. Inténtalo de nuevo."))


if __name__ == "__main__":
    providers = []
    if _gemini_keys: providers.append(f"Gemini ×{len(_gemini_keys)}")
    if _groq_clients: providers.append(f"Groq ×{len(_groq_clients)}")
    print("=" * 50)
    print(f"  MediaBot — {' + '.join(providers)}")
    print("  Corriendo en http://0.0.0.0:5000")
    print("  Ctrl+C para parar")
    print("=" * 50)
    app.run(host="0.0.0.0", port=5000, debug=False)
