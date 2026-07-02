#!/bin/bash
# Funciones compartidas por todos los pasos del asistente.
# Este fichero se carga con "source", nunca se ejecuta directamente.

SS_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SS_REAL_USER="${SUDO_USER:-$USER}"
SS_REAL_HOME="$(getent passwd "$SS_REAL_USER" | cut -d: -f6)"
LOG_FILE="$SS_REAL_HOME/server-setup.log"
ANSWERS_FILE="$SS_REAL_HOME/.server-setup-answers.json"
DRY_RUN="${DRY_RUN:-false}"

log() {
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] $*" >> "$LOG_FILE"
}

die() {
    log "ERROR: $*"
    whiptail --title "Ha ocurrido un error" --msgbox "$*\n\nDetalles guardados en $LOG_FILE" 12 70 3>&1 1>&2 2>&3 || true
    exit 1
}

require_root() {
    if [ "$(id -u)" -ne 0 ]; then
        echo "Este asistente necesita permisos de administrador."
        echo "Ejecútalo así: sudo bash install.sh"
        exit 1
    fi
}

# run_cmd <comando...>  — respeta --dry-run: en ese modo solo lo anuncia.
run_cmd() {
    log "CMD: $*"
    if [ "$DRY_RUN" = "true" ]; then
        echo "[SIMULADO] $*"
        return 0
    fi
    "$@" >> "$LOG_FILE" 2>&1
}

apt_install_quiet() {
    log "apt install: $*"
    if [ "$DRY_RUN" = "true" ]; then
        echo "[SIMULADO] apt-get install -y $*"
        return 0
    fi
    DEBIAN_FRONTEND=noninteractive apt-get install -y -qq "$@" >> "$LOG_FILE" 2>&1
}

md5_of() {
    printf '%s' "$1" | md5sum | cut -d' ' -f1
}

# Renderiza una plantilla con envsubst, limitando la sustitución a las
# variables indicadas (evita que se cuelen $HOME, $PATH, etc. por accidente).
# Uso: render_template plantilla.tpl destino '$VAR1,$VAR2,$VAR3'
render_template() {
    local template="$1" dest="$2" vars="$3"
    log "Generando $dest desde $template"
    if [ "$DRY_RUN" = "true" ]; then
        echo "[SIMULADO] escribir $dest a partir de $template"
        return 0
    fi
    envsubst "$vars" < "$template" > "$dest"
}

# --- Almacén de respuestas (para poder relanzar el asistente sin repetir preguntas) ---

answers_init() {
    [ -f "$ANSWERS_FILE" ] || echo '{}' > "$ANSWERS_FILE"
    chown "$SS_REAL_USER":"$SS_REAL_USER" "$ANSWERS_FILE" 2>/dev/null || true
    chmod 600 "$ANSWERS_FILE"
}

# answers_get <clave> [valor_por_defecto]
answers_get() {
    local key="$1" default="${2:-}"
    local val
    val="$(jq -r --arg k "$key" '.[$k] // empty' "$ANSWERS_FILE" 2>/dev/null)"
    [ -n "$val" ] && echo "$val" || echo "$default"
}

# answers_set <clave> <valor>
answers_set() {
    local key="$1" value="$2" tmp
    if [ "$DRY_RUN" = "true" ]; then
        return 0
    fi
    tmp="$(jq --arg k "$key" --arg v "$value" '.[$k] = $v' "$ANSWERS_FILE")"
    echo "$tmp" > "$ANSWERS_FILE"
}

# Detecta la IP local (la que usa la máquina para salir a internet / a la LAN).
detect_lan_ip() {
    ip -4 route get 1.1.1.1 2>/dev/null | awk '{for(i=1;i<=NF;i++) if ($i=="src") print $(i+1)}'
}
