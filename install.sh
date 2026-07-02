#!/bin/bash
# Punto de entrada del asistente de instalación.
# Uso normal:    sudo bash install.sh
# Modo de prueba: sudo bash install.sh --dry-run   (no cambia nada, solo explica qué haría)

SS_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
set -u

DRY_RUN=false
for arg in "$@"; do
    case "$arg" in
        --dry-run) DRY_RUN=true ;;
        *) echo "Argumento no reconocido: $arg" ; exit 1 ;;
    esac
done
export DRY_RUN

# --- Comprobaciones previas a poder mostrar ninguna pantalla ---

if [ "$(id -u)" -ne 0 ]; then
    echo "Este asistente necesita permisos de administrador."
    echo "Ejecútalo así:  sudo bash install.sh"
    exit 1
fi

if ! command -v whiptail >/dev/null 2>&1; then
    echo "Instalando una pequeña utilidad necesaria para mostrar el asistente..."
    apt-get update -qq && apt-get install -y -qq whiptail
fi

# shellcheck source=lib/common.sh
source "$SS_ROOT/lib/common.sh"
# shellcheck source=lib/ui.sh
source "$SS_ROOT/lib/ui.sh"

answers_init
export MB_USER="$SS_REAL_USER" MB_HOME="$SS_REAL_HOME"
log "===== Arrancando el asistente ($([ "$DRY_RUN" = "true" ] && echo modo-prueba || echo real)) ====="

source "$SS_ROOT/steps/00_bienvenida.sh"
source "$SS_ROOT/steps/10_sistema_base.sh"

SELECCION="$(ui_checklist "Qué quieres instalar" "Marca lo que quieras instalar o revisar (todo viene marcado por defecto). Si algo ya está instalado de una vez anterior, puedes desmarcarlo para no tocarlo." \
    "QBIT" "qBittorrent (descargas por torrent)" ON \
    "AMULE" "aMule (descargas eMule)" ON \
    "PLEX" "Plex (ver tus películas y series)" ON \
    "MEDIABOT" "MediaBot (el chat con IA)" ON \
    "TAILSCALE" "Tailscale (acceso desde fuera de casa)" ON)"

source "$SS_ROOT/steps/20_discos.sh"

[[ "$SELECCION" == *TAILSCALE* ]] && source "$SS_ROOT/steps/15_tailscale.sh"
[[ "$SELECCION" == *QBIT* ]] && source "$SS_ROOT/steps/30_qbittorrent.sh"
[[ "$SELECCION" == *AMULE* ]] && source "$SS_ROOT/steps/40_amule.sh"
[[ "$SELECCION" == *PLEX* ]] && source "$SS_ROOT/steps/50_plex.sh"
[[ "$SELECCION" == *MEDIABOT* ]] && source "$SS_ROOT/steps/60_mediabot.sh"

source "$SS_ROOT/steps/70_cron_movimiento.sh"
source "$SS_ROOT/steps/80_resumen_final.sh"

log "===== Asistente terminado ====="
clear
echo "Instalación terminada. Resumen guardado en $SS_REAL_HOME/mis-herramientas.txt"
