#!/bin/bash
# Instala y configura aMule (daemon + interfaz web). Se ejecuta con "source"
# desde install.sh. Necesita $MB_STAGING_MOVIES y $MB_STAGING_SERIES.

ui_msg "aMule" "Voy a instalar aMule, el programa que busca y descarga archivos en la red eMule/Kad. También tiene su propia página web privada.

Elige una contraseña para entrar a esa página (se usará también para la conexión interna del programa)."

MB_AMULE_PASS="$(ui_password_confirm "Contraseña de aMule" "Elige una contraseña para aMule (no se verá al escribirla):")"
MB_AMULE_PASS_MD5="$(md5_of "$MB_AMULE_PASS")"

ui_msg "HispaShare (opcional)" "La interfaz de aMule incluye un buscador de enlaces en HispaShare, una web de descargas en castellano. Es opcional: si no tienes cuenta, deja los campos en blanco y simplemente no se podrá usar ese buscador concreto."

MB_HISPASHARE_USER="$(ui_input "Usuario de HispaShare" "Usuario de tu cuenta de HispaShare (déjalo en blanco si no tienes):" "$(answers_get hispashare_user)")"
MB_HISPASHARE_PASS="$(ui_input "Contraseña de HispaShare" "Contraseña de tu cuenta de HispaShare (déjalo en blanco si no tienes):" "$(answers_get hispashare_pass)")"

ui_msg "Carátulas de películas (TMDB, opcional)" "La interfaz de aMule puede mostrar películas populares con sus carátulas usando TMDB (la base de datos de cine). Para ello necesita un 'token de lectura' gratuito.

Cómo conseguirlo: entra en https://www.themoviedb.org/settings/api (crea una cuenta gratis si no tienes) y copia el 'Token de acceso de lectura de API (v4 auth)'. Si lo dejas en blanco, todo lo demás funcionará igual pero esa pestaña de carátulas aparecerá vacía."

MB_TMDB_WEBUI_TOKEN="$(ui_input "Token de lectura de TMDB" "Pega tu token de lectura v4 de TMDB (o déjalo en blanco):" "$(answers_get tmdb_webui_token)")"

apt_install_quiet amule-daemon amule-utils

MB_AMULE_HOMEDIR="$SS_REAL_HOME/.aMule"
MB_AMULE_TEMPDIR="$MB_AMULE_HOMEDIR/Temp"
MB_AMULE_TEMPLATE_NAME="mediabot-theme"
MB_AMULE_THEME_DIR="/usr/share/amule/webserver/$MB_AMULE_TEMPLATE_NAME"

run_cmd mkdir -p "$MB_AMULE_TEMPDIR"
run_cmd chown -R "$SS_REAL_USER":"$SS_REAL_USER" "$MB_AMULE_HOMEDIR"

export MB_AMULE_TEMPDIR MB_MOVIES_PATH="$MB_STAGING_MOVIES" MB_SERIES_PATH="$MB_STAGING_SERIES" \
       MB_AMULE_OSDIR="$MB_AMULE_HOMEDIR/" MB_AMULE_PASS_MD5 MB_AMULE_TEMPLATE_NAME
render_template "$SS_ROOT/templates/amule.conf.tpl" "$MB_AMULE_HOMEDIR/amule.conf" \
    '$MB_AMULE_TEMPDIR,$MB_MOVIES_PATH,$MB_SERIES_PATH,$MB_AMULE_OSDIR,$MB_AMULE_PASS_MD5,$MB_AMULE_TEMPLATE_NAME'
run_cmd chown "$SS_REAL_USER":"$SS_REAL_USER" "$MB_AMULE_HOMEDIR/amule.conf"

# Interfaz web personalizada: se copia tal cual, salvo los ficheros que llevan
# credenciales o claves (HispaShare y el token de TMDB), que se generan aparte
# a partir de la plantilla para no dejar secretos escritos en el repositorio.
run_cmd mkdir -p "$MB_AMULE_THEME_DIR"
run_cmd rsync -a \
    --exclude 'hispashareapi.php' \
    --exclude 'popular.html' \
    --exclude 'amuleweb-main-movies.php' \
    "$SS_ROOT/assets/amule-webui/" "$MB_AMULE_THEME_DIR/"
export MB_HISPASHARE_USER MB_HISPASHARE_PASS MB_TMDB_WEBUI_TOKEN
render_template "$SS_ROOT/assets/amule-webui/hispashareapi.php" "$MB_AMULE_THEME_DIR/hispashareapi.php" \
    '$MB_HISPASHARE_USER,$MB_HISPASHARE_PASS'
render_template "$SS_ROOT/assets/amule-webui/popular.html" "$MB_AMULE_THEME_DIR/popular.html" \
    '$MB_TMDB_WEBUI_TOKEN'
render_template "$SS_ROOT/assets/amule-webui/amuleweb-main-movies.php" "$MB_AMULE_THEME_DIR/amuleweb-main-movies.php" \
    '$MB_TMDB_WEBUI_TOKEN'
run_cmd chown -R "$SS_REAL_USER":"$SS_REAL_USER" "$MB_AMULE_THEME_DIR"

export MB_USER="$SS_REAL_USER" MB_AMULE_PASS
render_template "$SS_ROOT/templates/amuled.service.tpl" /etc/systemd/system/amuled.service '$MB_USER'
render_template "$SS_ROOT/templates/amuleweb.service.tpl" /etc/systemd/system/amuleweb.service '$MB_USER,$MB_AMULE_PASS'

run_cmd systemctl daemon-reload
run_cmd systemctl enable amuled
run_cmd systemctl restart amuled
sleep 2
run_cmd systemctl enable amuleweb
run_cmd systemctl restart amuleweb

answers_set "amule_pass" "$MB_AMULE_PASS"
answers_set "hispashare_user" "$MB_HISPASHARE_USER"
answers_set "hispashare_pass" "$MB_HISPASHARE_PASS"
answers_set "tmdb_webui_token" "$MB_TMDB_WEBUI_TOKEN"

ui_msg "aMule listo" "aMule ya está instalado y funcionando. Su página web está en el puerto 4711."
