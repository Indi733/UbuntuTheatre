#!/bin/bash
# Instala Plex y guía al usuario por la única parte que no se puede automatizar:
# el inicio de sesión desde el navegador. Se ejecuta con "source" desde install.sh.
# Necesita $MB_LONGTERM_MOVIES y $MB_LONGTERM_SERIES.

ui_msg "Plex" "Voy a instalar Plex, el programa que te deja ver tus películas y series desde la tele, el móvil o el navegador, con carátulas y todo organizado.

Plex obliga a iniciar sesión con una cuenta desde un navegador la primera vez — es el único paso que tendrás que hacer tú a mano."

if ! command -v plexmediaserver >/dev/null 2>&1 && [ "$DRY_RUN" != "true" ]; then
    run_cmd bash -c 'curl -fsSL https://downloads.plex.tv/plex-keys/PlexSign.key | gpg --dearmor -o /usr/share/keyrings/plex-archive-keyring.gpg'
    echo "deb [signed-by=/usr/share/keyrings/plex-archive-keyring.gpg] https://downloads.plex.tv/repo/deb public main" > /etc/apt/sources.list.d/plexmediaserver.list
    run_cmd apt-get update -qq
fi
apt_install_quiet plexmediaserver

run_cmd systemctl enable plexmediaserver
run_cmd systemctl restart plexmediaserver

MB_LAN_IP="$(detect_lan_ip)"

ui_msg "Ahora te toca a ti: iniciar sesión en Plex" "1. Desde OTRO dispositivo conectado a tu misma WiFi (móvil, portátil...), abre el navegador y ve a:

   http://$MB_LAN_IP:32400/web

2. Inicia sesión con tu cuenta de Plex (o créate una gratis).
3. Cuando te lo pida, ponle un nombre a este servidor y termina el asistente de Plex.
4. Añade dos bibliotecas:
   • Tipo Películas → carpeta: $MB_LONGTERM_MOVIES
   • Tipo Series de TV → carpeta: $MB_LONGTERM_SERIES

Pulsa Aceptar aquí SOLO cuando ya hayas terminado esos pasos."

MB_PLEX_TOKEN=""
MB_PLEX_MOVIES_SECTION=""
MB_PLEX_SERIES_SECTION=""

if [ "$DRY_RUN" = "true" ]; then
    echo "[SIMULADO] pedir usuario/token de Plex y detectar las secciones de la biblioteca"
else
    while [ -z "$MB_PLEX_TOKEN" ]; do
        METODO="$(ui_menu "Conseguir el token de Plex" "MediaBot necesita una 'llave' (token) para poder hablar con tu Plex. Elige cómo prefieres conseguirla:" \
            "auto" "Iniciar sesión con mi usuario/contraseña de Plex (no se guarda, solo se usa una vez)" \
            "manual" "Ya tengo el token y lo voy a pegar yo mismo")"

        if [ "$METODO" = "auto" ]; then
            PLEX_USER="$(ui_input "Cuenta de Plex" "Email o usuario de tu cuenta de Plex:" "")"
            PLEX_PASS="$(ui_password "Cuenta de Plex" "Contraseña de tu cuenta de Plex (no se guarda en ningún sitio):")"
            RESP="$(curl -s -X POST "https://plex.tv/users/sign_in.json" \
                -H "X-Plex-Client-Identifier: server-setup-installer" \
                -H "X-Plex-Product: Asistente de instalacion" \
                --data-urlencode "user[login]=$PLEX_USER" \
                --data-urlencode "user[password]=$PLEX_PASS")"
            MB_PLEX_TOKEN="$(echo "$RESP" | jq -r '.user.authToken // empty')"
            unset PLEX_PASS
            if [ -z "$MB_PLEX_TOKEN" ]; then
                ui_msg "No se ha podido iniciar sesión" "No he podido validar ese usuario/contraseña (si tienes verificación en dos pasos, tendrás que usar el método manual). Vamos a intentarlo otra vez."
            fi
        else
            ui_msg "Cómo conseguir el token manualmente" "1. En el navegador donde iniciaste sesión en Plex, abre cualquier película o serie.
2. Pulsa los tres puntos (...) → 'Obtener información' → 'Ver XML'.
3. En la dirección que se abre, busca el trozo que dice X-Plex-Token=ALGO y copia solo ese ALGO."
            MB_PLEX_TOKEN="$(ui_input "Token de Plex" "Pega aquí el token:" "")"
        fi
    done

    for _ in $(seq 1 3); do
        SECCIONES="$(curl -s -H "Accept: application/json" "http://localhost:32400/library/sections?X-Plex-Token=$MB_PLEX_TOKEN")"
        MB_PLEX_MOVIES_SECTION="$(echo "$SECCIONES" | jq -r '.MediaContainer.Directory[]? | select(.type=="movie") | .key' | head -1)"
        MB_PLEX_SERIES_SECTION="$(echo "$SECCIONES" | jq -r '.MediaContainer.Directory[]? | select(.type=="show") | .key' | head -1)"
        [ -n "$MB_PLEX_MOVIES_SECTION" ] && [ -n "$MB_PLEX_SERIES_SECTION" ] && break
        ui_msg "Todavía no veo tus bibliotecas" "No encuentro todavía una biblioteca de Películas y otra de Series en tu Plex. Asegúrate de haberlas creado en http://$MB_LAN_IP:32400/web y pulsa Aceptar para volver a comprobarlo."
    done

    if [ -z "$MB_PLEX_MOVIES_SECTION" ] || [ -z "$MB_PLEX_SERIES_SECTION" ]; then
        ui_msg "Aviso" "No he podido detectar automáticamente tus bibliotecas de Plex. MediaBot se instalará igualmente; más tarde puedes volver a ejecutar este asistente y elegir solo el paso de Plex para terminar de enlazarlo."
    fi
fi

answers_set "plex_token" "$MB_PLEX_TOKEN"
answers_set "plex_movies_section" "$MB_PLEX_MOVIES_SECTION"
answers_set "plex_series_section" "$MB_PLEX_SERIES_SECTION"

ui_msg "Plex listo" "Plex ya está instalado y conectado con MediaBot."
