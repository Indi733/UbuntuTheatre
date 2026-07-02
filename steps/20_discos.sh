#!/bin/bash
# Rutas de trabajo + almacenamiento a largo plazo (disco externo opcional).
# Se ejecuta con "source" desde install.sh.
#
# Hay dos tipos de carpeta:
#   - "de trabajo" (staging): donde qBittorrent/aMule dejan lo que están
#     descargando ahora mismo. Siempre está en el disco del propio servidor.
#   - "definitiva" (long-term): donde se quedan las películas/series ya
#     terminadas para que Plex las vea. Puede ser la misma carpeta de trabajo,
#     o un disco externo aparte si el usuario tiene uno.

ui_msg "Dónde se guardan las películas y series" "Ahora te voy a preguntar por las carpetas donde se van a guardar las descargas mientras se completan, y dónde quieres que se queden guardadas para siempre (para verlas luego en Plex)."

MB_STAGING_MOVIES="$(ui_input "Carpeta de descargas en curso (películas)" "¿En qué carpeta quieres que se descarguen las películas mientras se completan?" "$(answers_get staging_movies "$SS_REAL_HOME/Downloads")")"
MB_STAGING_SERIES="$(ui_input "Carpeta de descargas en curso (series)" "¿Y las series mientras se completan?" "$(answers_get staging_series "$SS_REAL_HOME/Series")")"

run_cmd mkdir -p "$MB_STAGING_MOVIES" "$MB_STAGING_SERIES"
run_cmd chown "$SS_REAL_USER":"$SS_REAL_USER" "$MB_STAGING_MOVIES" "$MB_STAGING_SERIES"
answers_set "staging_movies" "$MB_STAGING_MOVIES"
answers_set "staging_series" "$MB_STAGING_SERIES"

MB_LONGTERM_MOVIES="$MB_STAGING_MOVIES"
MB_LONGTERM_SERIES="$MB_STAGING_SERIES"
DISCO_ELEGIDO=""

if ui_yesno "Disco externo" "¿Tienes un disco duro externo YA FORMATEADO conectado a este servidor donde quieras guardar las películas y series a largo plazo?

Si no tienes uno, o no sabes qué significa esto, elige \"No\" — se guardará todo en las mismas carpetas de este servidor."; then

    apt_install_quiet smartmontools hdparm

    # Construir lista de particiones candidatas (con sistema de archivos, sin la de arranque).
    # MOUNTPOINT va al final a propósito: si está vacío, awk no desalinea el resto de columnas.
    mapfile -t DISCOS < <(lsblk -rno NAME,SIZE,FSTYPE,TYPE,MOUNTPOINT | awk '$4=="part" && $3!="" {printf "%s|%s|%s|%s\n",$1,$2,$3,$5}')

    if [ "${#DISCOS[@]}" -eq 0 ]; then
        ui_msg "No se ha encontrado ningún disco" "No veo ningún disco externo ya formateado conectado ahora mismo. Voy a continuar usando las mismas carpetas de este servidor; puedes volver a ejecutar el asistente más tarde cuando conectes el disco."
    else
        MENU_ARGS=()
        for entry in "${DISCOS[@]}"; do
            IFS='|' read -r name size fstype mountpoint <<< "$entry"
            desc="$size, $fstype"
            [ -n "$mountpoint" ] && desc="$desc, ya montado en $mountpoint"
            MENU_ARGS+=("$name" "$desc")
        done
        MENU_ARGS+=("NINGUNO" "No usar disco externo")

        DISCO_ELEGIDO="$(ui_menu "Elige el disco" "Estos son los discos con datos que he encontrado. Elige el que quieras usar para guardar tus películas y series:" "${MENU_ARGS[@]}")"

        if [ -n "$DISCO_ELEGIDO" ] && [ "$DISCO_ELEGIDO" != "NINGUNO" ]; then
            UUID="$(blkid -s UUID -o value "/dev/$DISCO_ELEGIDO")"
            FSTYPE="$(blkid -s TYPE -o value "/dev/$DISCO_ELEGIDO")"
            MOUNTPOINT="$(ui_input "Carpeta de montaje" "¿En qué carpeta quieres que aparezca el disco? (se creará si no existe)" "/mnt/almacenamiento")"

            run_cmd mkdir -p "$MOUNTPOINT"
            if [ -z "$(grep -F "$UUID" /etc/fstab 2>/dev/null)" ]; then
                run_cmd cp /etc/fstab "/etc/fstab.backup.$(date +%Y%m%d%H%M%S)"
                if [ "$DRY_RUN" != "true" ]; then
                    echo "UUID=$UUID $MOUNTPOINT $FSTYPE defaults,noatime,nofail,x-systemd.device-timeout=10 0 2" >> /etc/fstab
                fi
                log "Añadida entrada de fstab para UUID=$UUID en $MOUNTPOINT"
            fi
            run_cmd mount "$MOUNTPOINT"
            if [ "$DRY_RUN" != "true" ] && ! mountpoint -q "$MOUNTPOINT"; then
                ui_msg "No se ha podido montar el disco" "Algo ha fallado al montar el disco en $MOUNTPOINT (revisa $LOG_FILE). Voy a continuar usando las carpetas de este servidor; puedes revisarlo y volver a ejecutar el asistente después."
                MB_LONGTERM_MOVIES="$MB_STAGING_MOVIES"
                MB_LONGTERM_SERIES="$MB_STAGING_SERIES"
            else
                MB_LONGTERM_MOVIES="$MOUNTPOINT/Peliculas"
                MB_LONGTERM_SERIES="$MOUNTPOINT/Series"
                run_cmd mkdir -p "$MB_LONGTERM_MOVIES" "$MB_LONGTERM_SERIES"
                run_cmd chown -R "$SS_REAL_USER":"$SS_REAL_USER" "$MOUNTPOINT"

                if ui_yesno "Proteger el disco" "Puedo activar un modo de bajo consumo: el disco se \"duerme\" tras una hora sin usarse, para que dure más tiempo. ¿Lo activo?"; then
                    SERIAL="$(udevadm info --query=property --name="/dev/$DISCO_ELEGIDO" 2>/dev/null | awk -F= '/^ID_SERIAL_SHORT=/{print $2}')"
                    if [ -n "$SERIAL" ] && [ "$DRY_RUN" != "true" ]; then
                        RULES=/etc/udev/rules.d/69-hdd-spindown.rules
                        echo "ACTION==\"add\", SUBSYSTEM==\"block\", KERNEL==\"sd[a-z]\", ENV{ID_SERIAL_SHORT}==\"$SERIAL\", RUN+=\"/usr/sbin/hdparm -S 242 /dev/%k\"" >> "$RULES"
                        udevadm control --reload-rules
                        hdparm -S 242 "/dev/$DISCO_ELEGIDO" > /dev/null 2>&1 || true
                    fi
                    log "Modo de bajo consumo activado para /dev/$DISCO_ELEGIDO"
                fi
            fi
        fi
    fi
fi

answers_set "longterm_movies" "$MB_LONGTERM_MOVIES"
answers_set "longterm_series" "$MB_LONGTERM_SERIES"
answers_set "disco_usado" "$([ "$MB_LONGTERM_MOVIES" != "$MB_STAGING_MOVIES" ] && echo si || echo no)"
