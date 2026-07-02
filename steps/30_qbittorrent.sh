#!/bin/bash
# Instala y configura qBittorrent (el gestor de descargas de torrents).
# Se ejecuta con "source" desde install.sh. Necesita $MB_STAGING_MOVIES y
# $MB_STAGING_SERIES ya definidos por steps/20_discos.sh.

ui_msg "qBittorrent" "Voy a instalar qBittorrent, el programa que descarga las películas y series por torrent. Se controla desde una página web privada.

Primero elige el usuario y la contraseña que quieras usar para entrar a esa página."

MB_QBIT_USER="$(ui_input "Usuario de qBittorrent" "Elige un nombre de usuario para entrar a qBittorrent:" "$(answers_get qbit_user admin)")"
MB_QBIT_PASS="$(ui_password_confirm "Contraseña de qBittorrent" "Elige una contraseña para entrar a qBittorrent (no se verá al escribirla):")"

apt_install_quiet qbittorrent-nox

render_template "$SS_ROOT/templates/qbittorrent-nox.service.tpl" /etc/systemd/system/qbittorrent-nox.service '$MB_USER'
run_cmd systemctl daemon-reload
run_cmd systemctl enable qbittorrent-nox
run_cmd systemctl restart qbittorrent-nox

QBIT_BASE="http://localhost:8080"
COOKIE_JAR="$(mktemp)"

if [ "$DRY_RUN" = "true" ]; then
    echo "[SIMULADO] configurar usuario/contraseña y rutas de qBittorrent vía su API"
else
    ui_msg "Un momento..." "Esperando a que qBittorrent arranque por primera vez."

    TEMP_PASS=""
    for _ in $(seq 1 15); do
        TEMP_PASS="$(journalctl -u qbittorrent-nox --no-pager 2>/dev/null | grep -oP 'temporary password.*:\s*\K\S+' | tail -1)"
        [ -n "$TEMP_PASS" ] && break
        sleep 1
    done

    if [ -z "$TEMP_PASS" ]; then
        # Puede que ya estuviera configurado de antes (reinstalación). Pedimos la contraseña actual.
        TEMP_PASS="$(ui_password "Contraseña actual de qBittorrent" "No he detectado una contraseña temporal nueva — puede que qBittorrent ya estuviera configurado antes en este servidor.

Escribe la contraseña ACTUAL de qBittorrent para poder actualizarla (si no la sabes, prueba con 'adminadmin'):")"
    fi

    curl -s -c "$COOKIE_JAR" -H "Referer: $QBIT_BASE" \
        --data-urlencode "username=admin" --data-urlencode "password=$TEMP_PASS" \
        "$QBIT_BASE/api/v2/auth/login" >> "$LOG_FILE" 2>&1

    curl -s -b "$COOKIE_JAR" -H "Referer: $QBIT_BASE" \
        --data-urlencode "category=Series" --data-urlencode "savePath=$MB_STAGING_SERIES" \
        "$QBIT_BASE/api/v2/torrents/createCategory" >> "$LOG_FILE" 2>&1

    PREFS_JSON="$(jq -n --arg u "$MB_QBIT_USER" --arg p "$MB_QBIT_PASS" --arg sp "$MB_STAGING_MOVIES" \
        '{web_ui_username:$u, web_ui_password:$p, save_path:$sp}')"

    curl -s -b "$COOKIE_JAR" -H "Referer: $QBIT_BASE" \
        --data-urlencode "json=$PREFS_JSON" \
        "$QBIT_BASE/api/v2/app/setPreferences" >> "$LOG_FILE" 2>&1

    log "qBittorrent configurado: usuario=$MB_QBIT_USER, carpeta películas=$MB_STAGING_MOVIES, categoría Series=$MB_STAGING_SERIES"
fi
rm -f "$COOKIE_JAR"

answers_set "qbit_user" "$MB_QBIT_USER"
answers_set "qbit_pass" "$MB_QBIT_PASS"

ui_msg "qBittorrent listo" "qBittorrent ya está instalado y funcionando en el puerto 8080 con el usuario y contraseña que has elegido."
