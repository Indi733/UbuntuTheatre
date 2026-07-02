# MediaBot — Asistente de descargas de películas y series

Herramienta CLI pensada para ser usada por una IA como asistente. El usuario pide una película o serie en lenguaje natural, la IA ejecuta los comandos de terminal, elige el mejor resultado y lo envía al qBittorrent del servidor.

**Instalación (solo la primera vez):**
```bash
pip3 install flask google-genai requests
```

---

## Comandos disponibles

```bash
python3 torr.py search "título"                          # busca torrents
python3 torr.py search "título S01E01" --source tpb      # solo TPB (para series)
python3 torr.py add "magnet:?xt=urn:btih:..."            # añade película
python3 torr.py add "magnet:?..." --category "Series"    # añade serie
python3 torr.py remove "magnet:?xt=urn:btih:..."         # elimina torrent y archivos
python3 torr.py categories                               # lista categorías del servidor
```

La salida de `search` es JSON con los campos:
- `title`: nombre completo del torrent
- `source`: TPB o YTS
- `quality`: 1080p, 720p, 480p, Unknown (4K filtrado automáticamente)
- `type`: BluRay, WEB, HDRip, Unknown (CAM/SCR/TS filtrado automáticamente)
- `seeders`: cuántas personas lo comparten — la herramienta filtra los < 7
- `size`: tamaño del archivo
- `magnet`: enlace magnet para usar en `add` o `remove`

---

## Instrucciones para la IA

### Paso 1 — ¿Es película o serie?

- **Película** → busca en YTS + TPB, añade sin categoría
- **Serie** (episodio o temporada) → busca solo en TPB (`--source tpb`), añade con `--category "Series"`

YTS solo tiene películas. Para series, TPB directamente.

### Paso 2 — Buscar

```bash
# Película:
python3 torr.py search "Oppenheimer 2023"

# Episodio concreto:
python3 torr.py search "Breaking Bad S03E05" --source tpb

# Temporada completa:
python3 torr.py search "Breaking Bad Season 3" --source tpb
```

### Paso 3 — Elegir el mejor resultado

**Filtros ya aplicados por la herramienta** (nunca aparecerán en resultados):
- 4K / 2160p / UHD
- CAM / SCR / TS / HDTS / TELESYNC / TELECINE
- Menos de 7 seeders

**Fuente preferida para películas:**
Prioriza resultados con "YIFY" o "YTS" en el título: tamaño predecible (1–2.1 GB), buena calidad.

**Calidad preferida: 720p por defecto**
- Si el mejor 720p tiene 20+ seeders: elige siempre 720p
- Si el mejor 720p tiene < 20 seeders Y el 1080p tiene el doble o más: elige 1080p

**Tamaño orientativo:**
- Películas: 1–2.1 GB. Descarta remuxes de 30–80 GB
- Series: packs de 2–8 GB por temporada; descarta remuxes de 40+ GB

**Idioma:**
Sin etiqueta = idioma original. Descarta doblaje explícito: `Spanish`, `Castellano`, `Latino`, `Dubbed`, etc.

**Tipo preferido:** BluRay > WEB > HDRip

**Si no hay resultados para un episodio concreto:** busca el pack de la temporada completa antes de rendirte.

**Confirmar siempre** qué se ha añadido con el título completo (incluyendo año) para que el usuario pueda verificarlo.

**Si el usuario dice que es incorrecto:** usar `remove` con el mismo magnet para eliminar torrent y archivos, luego buscar la versión correcta.

### Paso 4 — Añadir

```bash
python3 torr.py add "magnet:?xt=urn:btih:HASH..."                       # película
python3 torr.py add "magnet:?xt=urn:btih:HASH..." --category "Series"   # serie
```

`"success": true` → confirmar al usuario qué se añadió (título completo + calidad)
`"success": false` → mostrar el error y el magnet para añadir manualmente

---

## Configuración

Todo en `config.json`. La herramienta corre en el mismo servidor que qBittorrent y Plex, por lo que usa `localhost`.

El nombre de la categoría debe coincidir exactamente con el configurado en qBittorrent. Para verlo: `python3 torr.py categories`.
