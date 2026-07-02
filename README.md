<div align="center">

# 🎬 UbuntuTheatre — Tu cine en casa, en un solo comando

**Asistente guiado que convierte un Ubuntu Server recién instalado en un centro multimedia completo:
descargas por torrent y eMule, biblioteca Plex, un chat con IA para pedir pelis y series, y acceso
seguro desde fuera de casa.**

[![License: MIT](https://img.shields.io/badge/Licencia-MIT-yellow.svg)](LICENSE)
[![Bash](https://img.shields.io/badge/Bash-4EAA25?logo=gnubash&logoColor=white)](install.sh)
[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](assets/mediabot)
[![Ubuntu Server](https://img.shields.io/badge/Ubuntu%20Server-24.04-E95420?logo=ubuntu&logoColor=white)](https://ubuntu.com/download/server)
[![Sin conocimientos técnicos](https://img.shields.io/badge/Pensado%20para-cualquiera-brightgreen.svg)](#-despliegue-en-cualquier-pc)

</div>

---

## ⚡ Inicio rápido

En tu Ubuntu Server nuevo, solo dos comandos:

```bash
git clone https://github.com/Indi733/UbuntuTheatre.git
cd UbuntuTheatre
sudo bash install.sh
```

A partir de ahí, todo son menús en pantalla que te van guiando. ¿Quieres verlo sin instalar nada?
Añade `--dry-run` al final. Más detalles en [Despliegue en cualquier PC](#-despliegue-en-cualquier-pc).

---

## ✨ Qué hace

Instala y deja funcionando, en un Ubuntu Server nuevo, exactamente lo mismo que hay en el servidor
original, con menús de texto que te van guiando paso a paso (como el propio instalador de Ubuntu).
No hay que editar ficheros de configuración a mano: el asistente pregunta lo justo y genera todo por ti.

| Componente | Para qué sirve | Se instala si marcas… |
|---|---|---|
| 🧲 **qBittorrent** | Descargas por torrent, controlado desde su web | `qBittorrent` |
| 🐴 **aMule + WebUI** | Descargas de la red eMule/Kad, con una **interfaz web propia** (buscador, populares con carátulas, HispaShare) | `aMule` |
| 🍿 **Plex** | Ver tus películas y series en cualquier pantalla | `Plex` |
| 🤖 **MediaBot** | Chat con IA: pides *"descárgame Oppenheimer"* y él busca, elige la mejor versión y la manda a descargar | `MediaBot` |
| 🔒 **Tailscale** | Entrar a tu servidor desde fuera de casa de forma segura (VPN privada) | `Tailscale` |
| ⏱️ **Tarea automática** | Mueve las descargas terminadas a tu disco de almacenamiento | *(siempre)* |

Al terminar, el asistente muestra las **direcciones exactas** para entrar a cada herramienta desde tu
WiFi, y ese resumen queda guardado en `~/mis-herramientas.txt`.

---

## 🧭 Cómo funciona (arquitectura)

```
                 ┌───────────────────────────────────────────────┐
                 │                Ubuntu Server                  │
                 │                                               │
  Tú / la IA ──► │  🤖 MediaBot (Flask + Gemini/Groq)            │
  "pon la peli"  │        │  busca y decide                       │
                 │        ▼                                       │
                 │  🧲 qBittorrent ◄──┐   🐴 aMule + WebUI        │
                 │        │           │        │                  │
                 │        ▼           │        ▼                  │
                 │  📁 Descargas ─────┴────► ⏱️ cron: mover a…     │
                 │                              💽 Disco almacén   │
                 │                                   │            │
                 │                                   ▼            │
                 │                              🍿 Plex ──► TV/móvil│
                 │                                               │
                 │  🔒 Tailscale: acceso cifrado desde fuera      │
                 └───────────────────────────────────────────────┘
```

El instalador es modular: un fichero por pantalla en [`steps/`](steps/), funciones compartidas en
[`lib/`](lib/), y plantillas de configuración con marcadores `${...}` en [`templates/`](templates/)
que se rellenan con tus respuestas.

---

## 📋 Requisitos

- Un **Ubuntu Server** recién instalado (24.04 o similar) con conexión a internet.
- Acceso al servidor (por teclado y pantalla, o por SSH).
- *(Opcional)* Cuentas/claves gratuitas para las funciones con IA y carátulas — ver [Claves y cuentas](#-claves-y-cuentas-opcionales).

---

## 🚀 Despliegue en cualquier PC

**1. Copia esta carpeta al servidor nuevo.** Con un USB, o por red:

```bash
# Clonar desde GitHub directamente en el servidor:
git clone https://github.com/Indi733/UbuntuTheatre.git
cd UbuntuTheatre

# …o copiarla desde otro equipo:
scp -r UbuntuTheatre usuario@ip-del-servidor:~/
```

**2. Ejecútalo:**

```bash
sudo bash install.sh
```

El asistente te irá haciendo preguntas con pantallas de texto. Marca lo que quieras instalar
(todo viene marcado por defecto) y sigue las indicaciones. ¡Ya está!

### 🧪 Modo de prueba (no cambia nada)

```bash
sudo bash install.sh --dry-run
```

Recorre todas las pantallas y explica qué haría en cada paso, pero **no instala ni modifica nada**.
Ideal para revisarlo antes de usarlo en serio.

### 🔁 Volver a ejecutarlo más adelante

Puedes lanzar `sudo bash install.sh` otra vez cuando quieras — por ejemplo para conectar un disco
nuevo, cambiar una contraseña o reinstalar solo una pieza. La primera pantalla te deja elegir qué
partes tocar, y **no se te vuelve a preguntar lo que ya contestaste** (queda guardado en
`~/.server-setup-answers.json`, con permisos privados `600`).

---

## 🔑 Claves y cuentas (opcionales)

Algunas funciones necesitan una clave gratuita. Todas son **opcionales**: si las dejas en blanco, el
resto sigue funcionando. El asistente te pide cada una con instrucciones de dónde sacarla.

| Clave | Para qué | Dónde conseguirla |
|---|---|---|
| **Gemini API** (o Groq) | El cerebro de MediaBot | [aistudio.google.com/apikey](https://aistudio.google.com/apikey) · [console.groq.com](https://console.groq.com) |
| **TMDB — API key (v3)** | Que MediaBot reconozca títulos de pelis/series | [themoviedb.org/settings/api](https://www.themoviedb.org/settings/api) |
| **TMDB — token de lectura (v4)** | Pestaña de "populares" con carátulas en la WebUI de aMule | [themoviedb.org/settings/api](https://www.themoviedb.org/settings/api) → *Token de acceso de lectura (v4)* |
| **HispaShare** (usuario/clave) | Buscador de enlaces en castellano dentro de aMule | Tu cuenta de [hispashare](https://www.hispashare.com) |

> 🔐 **Sin secretos en el repositorio.** Ninguna clave está escrita en el código: el asistente las
> guarda en ficheros locales del servidor (`config.json`, `~/.server-setup-answers.json`) que están
> excluidos por [`.gitignore`](.gitignore). El token de TMDB de la WebUI se inyecta al instalar a
> partir de tu respuesta.

---

## 📂 Dónde queda todo (en el servidor)

| Fichero | Contenido |
|---|---|
| `~/mis-herramientas.txt` | Resumen de accesos y contraseñas |
| `~/server-setup.log` | Registro completo de la instalación |
| `~/.server-setup-answers.json` | Respuestas guardadas (para relanzar sin repetir) — permisos `600` |
| `~/MediaBot/` | Código y configuración de MediaBot |

---

## 🗂️ Estructura del proyecto

```
UbuntuTheatre/
├── install.sh              # Punto de entrada — sudo bash install.sh
├── lib/                    # Funciones compartidas
│   ├── common.sh           #   logging, plantillas, almacén de respuestas, apt…
│   └── ui.sh               #   menús y cuadros de texto (whiptail)
├── steps/                  # Un fichero por pantalla, en orden numérico
│   ├── 00_bienvenida.sh
│   ├── 10_sistema_base.sh
│   ├── 15_tailscale.sh
│   ├── 20_discos.sh
│   ├── 30_qbittorrent.sh
│   ├── 40_amule.sh
│   ├── 50_plex.sh
│   ├── 60_mediabot.sh
│   ├── 70_cron_movimiento.sh
│   └── 80_resumen_final.sh
├── templates/              # Configuración con marcadores ${...}
│   ├── amule.conf.tpl · amuled.service.tpl · amuleweb.service.tpl
│   ├── qbittorrent-nox.service.tpl · mediabot.service.tpl
│   ├── move_script.sh.tpl · config.json.tpl
├── assets/
│   ├── mediabot/           # Código de MediaBot (Flask + IA)  ·  ver su README
│   └── amule-webui/        # Interfaz web personalizada de aMule (GPL v3)
├── README.md
├── LICENSE                 # MIT (código propio) + notas de terceros
└── .gitignore
```

---

## 🧩 Un poco más de cada pieza

- **MediaBot** — Servicio Flask que expone `torr.py` (buscador de torrents en TPB/YTS/Bitsearch),
  `emule.py`/`hispashare.py` (búsquedas en eMule) y un chat con Gemini/Groq. La IA aplica reglas de
  calidad (prioriza 720p, filtra CAM/4K, descarta doblajes no pedidos…) y manda lo elegido a
  qBittorrent. Detalles en [`assets/mediabot/README.md`](assets/mediabot/README.md).
- **WebUI de aMule** — Tema web propio con buscador, populares con carátulas de TMDB e integración
  con HispaShare. Derivado de la plantilla *ReloadMateria* (GPL v3).
- **cron de movimiento** — Al terminar una descarga, la mueve del disco de trabajo al de
  almacenamiento para que Plex la indexe.

---

## ⚠️ Qué NO hace este asistente

- No formatea ni particiona discos: solo usa un disco externo **ya formateado**.
- No inicia sesión en Plex por ti (Plex obliga a hacerlo desde un navegador, una sola vez).
- No crea la Skill de Alexa: solo permite pegar los datos si ya tienes una hecha.

---

## 📜 Licencia y componentes de terceros

El código propio (`install.sh`, `lib/`, `steps/`, `templates/`, `assets/mediabot/`) se publica bajo
la **licencia [MIT](LICENSE)**.

Se incluyen componentes de terceros con su propia licencia:
- [`assets/amule-webui/`](assets/amule-webui/) — derivado de aMule / *ReloadMateria*, **GNU GPL v3**
  (ver [`assets/amule-webui/LICENSE`](assets/amule-webui/LICENSE)).
- **Bootstrap** y **jQuery** — licencia MIT.

---

## ⚖️ Aviso legal

Esta herramienta automatiza software de descarga P2P (qBittorrent, aMule) de uso legítimo. **Eres el
único responsable del contenido que descargues.** Utilízala únicamente para material que tengas
derecho a obtener (obras de dominio público, contenido con licencia libre, copias de seguridad
propias, etc.) y respeta las leyes de tu país. El autor no promueve ni ampara la infracción de
derechos de autor.

---

<div align="center">

Hecho con ❤️ para montar tu servidor multimedia sin dolores de cabeza · **[@Indi733](https://github.com/Indi733)**

</div>
