#!/usr/bin/env python3
"""
emule.py — Cliente HTTP para la interfaz web de aMule (Brax AmuleWebUI, puerto 4711).

Login:    GET  /?pass=<contraseña>              → cookie amuleweb_session_id
Añadir:   POST amuleweb-main-dload.php          campos: ed2klink, selectcat, Submit
Cancelar: POST amuleweb-main-dload.php          campos: command=cancel, <HASH>=on
Buscar:   POST amuleweb-main-search.php         campos: command=search, searchval, searchtype=Kad
Descargar resultado: POST amuleweb-main-search.php  campos: command=download, <HASH>=on
"""
import re
import time
import requests


class aMuleClient:
    def __init__(self, host: str, port: str, password: str):
        self.base = f"http://{host}:{port}"
        self.password = password
        self._session = requests.Session()
        self._session.headers.update({
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"
        })
        self._authenticated = False

    def login(self) -> bool:
        try:
            r = self._session.get(
                f"{self.base}/?pass={self.password}",
                timeout=10,
            )
            self._authenticated = r.status_code == 200 and "- Login" not in r.text
            return self._authenticated
        except Exception:
            return False

    def _ensure_auth(self) -> bool:
        if not self._authenticated:
            return self.login()
        return True

    # ── Añadir por enlace ed2k ─────────────────────────────────────────────────

    def _in_downloads(self, file_hash: str) -> bool:
        """True si el hash está en la cola de descargas de aMule."""
        time.sleep(2)
        return any(i["hash"] == file_hash.upper() for i in self.list_downloads())

    def add_link(self, ed2k: str) -> dict:
        """Añade un enlace ed2k a la cola de descarga de aMule."""
        if not self._ensure_auth():
            return {"success": False, "error": "No se pudo autenticar con aMule. Verifica amule_pass en config.json."}
        try:
            r = self._session.post(
                f"{self.base}/amuleweb-main-dload.php",
                data={
                    "ed2klink": ed2k,
                    "selectcat": "all",
                    "Submit":    "Download link",
                },
                timeout=15,
            )
            if r.status_code != 200:
                return {"success": False, "error": f"HTTP {r.status_code}"}
            # No fiarse del 200: la web UI falla en silencio. Confirmar en la cola.
            m = re.search(r"\|([0-9a-fA-F]{32})\|", ed2k)
            if m and not self._in_downloads(m.group(1)):
                return {"success": False,
                        "error": "aMule aceptó la petición pero el archivo no aparece en la cola."}
            return {"success": True}
        except Exception as e:
            return {"success": False, "error": str(e)}

    # ── Búsqueda en red eMule/Kad ──────────────────────────────────────────────

    def search_network(self, query: str, wait_seconds: int = 20) -> list[dict]:
        """
        Lanza una búsqueda Kad, espera wait_seconds y devuelve los resultados.
        Cada resultado: {hash, title, size, sources}
        """
        if not self._ensure_auth():
            return []
        try:
            self._session.post(
                f"{self.base}/amuleweb-main-search.php",
                data={
                    "command":    "search",
                    "searchval":  query,
                    "searchtype": "Kad",
                    "avail":      "1",
                    "Search":     "Search",
                },
                timeout=15,
            )
        except Exception:
            return []

        time.sleep(wait_seconds)

        try:
            r = self._session.get(f"{self.base}/amuleweb-main-search.php", timeout=15)
        except Exception:
            return []

        results = []
        # Cada fila: checkbox con nombre=HASH, label con título, td con tamaño, badge con fuentes
        for m in re.finditer(
            r'<input[^>]+name="([0-9A-Fa-f]{32})"[^>]*>.*?'
            r'<label[^>]*>(.*?)</label>.*?'
            r'<td[^>]*>([\d.,]+\s*\w+)</td>.*?'
            r'class="badge[^"]*">(\d+)</span>',
            r.text, re.S | re.I
        ):
            results.append({
                "hash":    m.group(1).upper(),
                "title":   re.sub(r'<[^>]+>', '', m.group(2)).strip(),
                "size":    m.group(3).strip(),
                "sources": int(m.group(4)),
            })
        return results

    def download_result(self, file_hash: str) -> dict:
        """Descarga un resultado de la búsqueda de red por su hash."""
        if not self._ensure_auth():
            return {"success": False, "error": "No se pudo autenticar con aMule."}
        try:
            r = self._session.post(
                f"{self.base}/amuleweb-main-search.php",
                data={
                    "command":          "download",
                    file_hash.upper():  "on",
                    # El PHP de la web UI aborta en silencio si falta targetcat
                    "targetcat":        "all",
                },
                timeout=15,
            )
            if r.status_code != 200:
                return {"success": False, "error": f"HTTP {r.status_code}"}
            if not self._in_downloads(file_hash):
                return {"success": False,
                        "error": "aMule aceptó la petición pero el archivo no aparece en la cola. "
                                 "Puede que los resultados de búsqueda hayan caducado: busca de nuevo."}
            return {"success": True}
        except Exception as e:
            return {"success": False, "error": str(e)}

    # ── Listado de descargas activas ───────────────────────────────────────────

    _STATUS_MAP = {
        "waiting":     ("Esperando fuentes", "stalled"),
        "downloading": ("Descargando", "down"),
        "paused":      ("Pausado", "paused"),
        "completing":  ("Finalizando", "down"),
        "complete":    ("Completado", "done"),
    }

    def list_downloads(self) -> list[dict]:
        """
        Parsea la tabla de descargas de la web UI de aMule.
        Cada item: {hash, name, size, downloaded, speed, progress, sources,
                    sources_active, state, kind}
        """
        if not self._ensure_auth():
            return []
        try:
            r = self._session.get(f"{self.base}/amuleweb-main-dload.php", timeout=10)
        except Exception:
            return []

        items = []
        # Cada fila empieza en su checkbox: name=<HASH de 32 hex>
        chunks = re.split(r'<input type="checkbox" name="([0-9A-Fa-f]{32})"', r.text)[1:]
        for file_hash, chunk in zip(chunks[0::2], chunks[1::2]):
            m_name = re.search(r"<b>&nbsp;(.*?)</b>", chunk, re.S)
            name = re.sub(r"<[^>]+>", "", m_name.group(1)).strip() if m_name else "?"

            # tds con class='texte' exacta: [tamaño, descargado, velocidad, fuentes, estado, prioridad]
            tds = [re.sub(r"&nbsp;?", " ", t).strip()
                   for t in re.findall(r"<td[^>]*class='texte'[^>]*>(.*?)</td", chunk, re.S)]
            size = downloaded = speed = ""
            sources = sources_active = 0
            status_raw = ""
            if len(tds) >= 5:
                size, downloaded, speed = tds[0], tds[1], tds[2]
                nums = re.findall(r"\d+", tds[3])
                if nums:
                    sources = int(nums[0])
                    sources_active = int(nums[1]) if len(nums) > 1 else 0
                status_raw = re.sub(r"<[^>]+>", "", tds[4]).strip()

            m_prog = re.search(r'aria-valuenow="([\d.]+)"', chunk)
            progress = float(m_prog.group(1)) if m_prog else 0.0

            label, kind = self._STATUS_MAP.get(
                status_raw.lower(), (status_raw or "?", "down"))
            if progress >= 100:
                label, kind = "Completado", "done"

            items.append({
                "hash":           file_hash.upper(),
                "name":           name,
                "size":           size,
                "downloaded":     downloaded,
                "speed":          speed if speed != "-" else "",
                "progress":       round(progress, 1),
                "sources":        sources,
                "sources_active": sources_active,
                "state":          label,
                "kind":           kind,
            })
        return items

    # ── Cancelar descarga ──────────────────────────────────────────────────────

    def cancel_link(self, ed2k_or_hash: str) -> dict:
        """
        Cancela una descarga. Acepta:
        - Un enlace ed2k completo (extrae el hash)
        - Un hash de 32 caracteres directamente
        """
        if ed2k_or_hash.startswith("ed2k://"):
            m = re.search(r"\|([0-9a-fA-F]{32})\|", ed2k_or_hash)
            if not m:
                return {"success": False, "error": "No se pudo extraer el hash del enlace ed2k."}
            file_hash = m.group(1).upper()
        elif re.match(r"^[0-9a-fA-F]{32}$", ed2k_or_hash):
            file_hash = ed2k_or_hash.upper()
        else:
            return {"success": False, "error": "Formato de enlace no reconocido."}

        if not self._ensure_auth():
            return {"success": False, "error": "No se pudo autenticar con aMule."}
        try:
            r = self._session.post(
                f"{self.base}/amuleweb-main-dload.php",
                data={"command": "cancel", file_hash: "on"},
                timeout=15,
            )
            if r.status_code != 200:
                return {"success": False, "error": f"HTTP {r.status_code}"}
            # La web UI puede fallar en silencio: confirmar que ya no está en la cola
            if self._in_downloads(file_hash):
                return {"success": False,
                        "error": "aMule aceptó la petición pero la descarga sigue en la cola."}
            return {"success": True}
        except Exception as e:
            return {"success": False, "error": str(e)}
