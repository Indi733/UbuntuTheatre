#!/bin/bash
# Crea las tareas programadas que mueven las descargas terminadas a su carpeta
# definitiva, solo si hay un disco de almacenamiento distinto al de trabajo.
# Se ejecuta con "source" desde install.sh.

if [ "$(answers_get disco_usado no)" != "si" ]; then
    log "No se usa un disco separado: no hace falta mover archivos, se omite este paso."
    return 0
fi

ui_msg "Moviendo las descargas terminadas" "Como vas a guardar las películas y series en un disco aparte, voy a crear una tarea automática que mueva cada archivo terminado desde la carpeta de descargas hasta ese disco, sin que tengas que hacerlo tú a mano."

export MB_MOVE_SOURCE="$MB_STAGING_MOVIES" MB_MOVE_DEST="$MB_LONGTERM_MOVIES" MB_MOVE_LOCKFILE="/tmp/move_peliculas.lock"
render_template "$SS_ROOT/templates/move_script.sh.tpl" "$SS_REAL_HOME/move_peliculas.sh" \
    '$MB_MOVE_SOURCE,$MB_MOVE_DEST,$MB_MOVE_LOCKFILE'

export MB_MOVE_SOURCE="$MB_STAGING_SERIES" MB_MOVE_DEST="$MB_LONGTERM_SERIES" MB_MOVE_LOCKFILE="/tmp/move_series.lock"
render_template "$SS_ROOT/templates/move_script.sh.tpl" "$SS_REAL_HOME/move_series.sh" \
    '$MB_MOVE_SOURCE,$MB_MOVE_DEST,$MB_MOVE_LOCKFILE'

run_cmd chmod +x "$SS_REAL_HOME/move_peliculas.sh" "$SS_REAL_HOME/move_series.sh"
run_cmd chown "$SS_REAL_USER":"$SS_REAL_USER" "$SS_REAL_HOME/move_peliculas.sh" "$SS_REAL_HOME/move_series.sh"

TAG="# gestionado-por-server-setup"
if [ "$DRY_RUN" != "true" ]; then
    { crontab -u "$SS_REAL_USER" -l 2>/dev/null | grep -vF "$TAG"; \
      echo "* * * * * $SS_REAL_HOME/move_peliculas.sh >> $SS_REAL_HOME/move_peliculas.log 2>&1 $TAG"; \
      echo "*/5 * * * * $SS_REAL_HOME/move_series.sh >> $SS_REAL_HOME/move_series.log 2>&1 $TAG"; \
    } | crontab -u "$SS_REAL_USER" -
    log "Tareas cron instaladas para $SS_REAL_USER"
else
    echo "[SIMULADO] instalar tareas cron de movimiento de archivos"
fi

ui_msg "Listo" "A partir de ahora, cada película o serie terminada se moverá sola a:

• $MB_LONGTERM_MOVIES
• $MB_LONGTERM_SERIES"
