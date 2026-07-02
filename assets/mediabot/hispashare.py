#!/usr/bin/env python3
"""
hispashare.py — Wrapper para HispaShare.org (búsqueda + extracción de enlaces ed2k).
Reescrito en Python a partir del wrapper PHP original.
"""
import random
import re
from urllib.parse import quote, unquote

import urllib3
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

import requests

try:
    from bs4 import BeautifulSoup
    _BS4 = True
except ImportError:
    _BS4 = False

_BASE = "https://www.hispashare.org"
_session: requests.Session | None = None
_logged_in = False


def _get_session() -> requests.Session:
    global _session
    if _session is None:
        _session = requests.Session()
        _session.headers.update({
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                          "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        })
        _session.verify = False
    return _session


def _do_login(username: str, password: str) -> bool:
    global _logged_in
    try:
        r = _get_session().post(
            _BASE + "/",
            data={"username": username, "password": password, "login": "Iniciar"},
            timeout=30,
            allow_redirects=True,
        )
        _logged_in = "logout" in r.text.lower() or "cerrar" in r.text.lower()
        return _logged_in
    except Exception:
        _logged_in = False
        return False


def _ensure_logged(username: str, password: str) -> None:
    if not _logged_in:
        _do_login(username, password)


def _needs_relogin(html: str) -> bool:
    return 'name="login"' in html or "nombre de usuario" in html.lower()


def search(username: str, password: str, query: str) -> list[dict]:
    """Busca en HispaShare. Devuelve lista de {title, year, url}."""
    if not _BS4:
        return [{"error": "Instala beautifulsoup4: pip install beautifulsoup4"}]
    _ensure_logged(username, password)
    s = _get_session()
    url = f"{_BASE}/?view=advsearch&advsrch=1&advtit={quote(query)}"
    global _logged_in
    for attempt in range(2):
        try:
            r = s.get(url, timeout=30)
        except Exception:
            return []
        if _needs_relogin(r.text):
            if attempt == 0:
                _logged_in = False
                _do_login(username, password)
                continue
            return []
        break
    else:
        return []

    soup = BeautifulSoup(r.text, "html.parser")
    results = []
    seen: set[str] = set()
    for a in soup.find_all("a", href=True):
        href = a["href"]
        if not href.startswith("?view=title&id="):
            continue
        if not a.find("small"):
            continue
        title = a.get_text(" ", strip=True)
        full_url = _BASE + "/" + href
        if full_url in seen:
            continue
        seen.add(full_url)
        year = None
        m = re.search(r"\(.*?(\d{4})\)$", title)
        if m:
            year = int(m.group(1))
        results.append({"title": title, "year": year, "url": full_url})
    return results[:10]


def get_links(username: str, password: str, url: str) -> list[dict]:
    """Devuelve lista de {url (ed2k), title, size, downloads} para una entrada de HispaShare."""
    if not _BS4:
        return []
    s = _get_session()
    global _logged_in
    for attempt in range(2):
        try:
            r = s.get(url, timeout=30)
        except Exception:
            return []
        if _needs_relogin(r.text):
            if attempt == 0:
                _logged_in = False
                _do_login(username, password)
                continue
            return []
        break
    else:
        return []

    soup = BeautifulSoup(r.text, "html.parser")
    links: list[dict] = []
    seen_ed2k: set[str] = set()

    for a in soup.find_all("a", href=True):
        href = a["href"]
        m = re.match(r"javascript:Download\((\d+)\s*,\s*['\"]?(\d+)['\"]?\)", href, re.I)
        if not m:
            continue
        id_, code = m.group(1), m.group(2)

        row = a.find_parent("tr")
        size, downloads = "", ""
        if row:
            cells = row.find_all("td", class_="SIZE")
            if cells:
                size = cells[0].get_text(strip=True)
            if len(cells) >= 2:
                downloads = cells[1].get_text(strip=True)

        ajax_url = (
            f"{_BASE}/ajax/download.php?id={id_}&code={code}"
            f"&nocache={random.randint(1_000_000, 9_999_999)}"
        )
        try:
            ajax = s.get(ajax_url, timeout=30)
        except Exception:
            continue

        for ed2k in re.findall(
            r"ed2k://\|file\|[^|]+\|\d+\|\w+\|(?:/|h=\w+\|(?:/)?)",
            ajax.text, re.I,
        ):
            if ed2k in seen_ed2k:
                continue
            seen_ed2k.add(ed2k)
            parts = ed2k.split("|")
            raw = parts[2] if len(parts) > 2 else "Unknown"
            title = unquote(raw.replace("+", " "))
            links.append({"url": ed2k, "title": title, "size": size, "downloads": downloads})

    return links
