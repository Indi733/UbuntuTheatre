#!/bin/bash
# Copia MediaBot y genera su config.json combinando lo ya configurado en pasos
# anteriores con las claves que solo el usuario puede aportar.
# Se ejecuta con "source" desde install.sh.

ui_msg "MediaBot" "Por último, voy a instalar MediaBot: el chat con inteligencia artificial donde le puedes pedir 'descárgame la última de Marvel' y él se encarga de buscarla y añadirla.

Para que funcione necesita dos claves gratuitas que solo tú puedes crear (son cuentas tuyas, no se comparten con nadie)."

ui_msg "Clave de Gemini (gratis)" "MediaBot usa Google Gemini como inteligencia artificial. Para conseguir tu clave gratuita:

1. Entra en https://aistudio.google.com/apikey con tu cuenta de Google.
2. Pulsa 'Create API key'.
3. Copia la clave que te da (empieza por 'AIza...') y pégala en la siguiente pantalla."

MB_GEMINI_KEY="$(ui_input "Clave de Gemini" "Pega aquí tu clave de Gemini:" "$(answers_get gemini_key)")"

ui_msg "Clave de TMDB (gratis)" "TMDB es la base de datos que usa MediaBot para identificar bien los títulos de películas y series. Para conseguir tu clave gratuita:

1. Entra en https://www.themoviedb.org/settings/api con una cuenta (gratis).
2. Solicita una 'API Key' de tipo 'Developer'.
3. Copia la clave (API Key, no la 'API Read Access Token') y pégala en la siguiente pantalla."

MB_TMDB_KEY="$(ui_input "Clave de TMDB" "Pega aquí tu clave de TMDB:" "$(answers_get tmdb_key)")"

MB_ALEXA_TOKEN="$(answers_get alexa_token)"
MB_ALEXA_SKILL_ID="$(answers_get alexa_skill_id)"
if ui_yesno "Integración avanzada con Alexa (opcional)" "¿Ya tienes creada tu propia Skill de Alexa en Amazon Developer Console y quieres conectarla con MediaBot?

Si no sabes qué es esto, elige \"No\" sin problema: MediaBot funciona perfectamente igual sin ello, solo perderías poder pedirle cosas por voz a un Echo."; then
    MB_ALEXA_TOKEN="$(ui_input "Token del webhook de Alexa" "Pega el token que hayas definido para tu webhook:" "$MB_ALEXA_TOKEN")"
    MB_ALEXA_SKILL_ID="$(ui_input "ID de la Skill de Alexa" "Pega el Skill ID (empieza por amzn1.ask.skill...):" "$MB_ALEXA_SKILL_ID")"
fi

MB_MEDIABOT_DIR="$SS_REAL_HOME/MediaBot"
run_cmd mkdir -p "$MB_MEDIABOT_DIR"
run_cmd rsync -a "$SS_ROOT/assets/mediabot/" "$MB_MEDIABOT_DIR/"
run_cmd chown -R "$SS_REAL_USER":"$SS_REAL_USER" "$MB_MEDIABOT_DIR"

log "Instalando dependencias Python de MediaBot"
run_cmd sudo -u "$SS_REAL_USER" pip3 install --user --break-system-packages -q flask google-genai requests beautifulsoup4

# Valores ya obtenidos en pasos anteriores — no se vuelven a preguntar.
export MB_HISPASHARE_USER="$(answers_get hispashare_user)"
export MB_HISPASHARE_PASS="$(answers_get hispashare_pass)"
export MB_AMULE_HOST="localhost" MB_AMULE_PORT="4711"
export MB_AMULE_PASS="$(answers_get amule_pass)"
export MB_QBIT_HOST="localhost" MB_QBIT_PORT="8080"
export MB_QBIT_USER="$(answers_get qbit_user)"
export MB_QBIT_PASS="$(answers_get qbit_pass)"
export MB_PLEX_HOST="localhost" MB_PLEX_PORT="32400"
export MB_PLEX_TOKEN="$(answers_get plex_token)"
export MB_PLEX_MOVIES_SECTION="$(answers_get plex_movies_section)"
export MB_PLEX_SERIES_SECTION="$(answers_get plex_series_section)"
export MB_GEMINI_KEY MB_TMDB_KEY MB_ALEXA_TOKEN MB_ALEXA_SKILL_ID

render_template "$SS_ROOT/templates/config.json.tpl" "$MB_MEDIABOT_DIR/config.json" \
    '$MB_HISPASHARE_USER,$MB_HISPASHARE_PASS,$MB_AMULE_HOST,$MB_AMULE_PORT,$MB_AMULE_PASS,$MB_QBIT_HOST,$MB_QBIT_PORT,$MB_QBIT_USER,$MB_QBIT_PASS,$MB_GEMINI_KEY,$MB_TMDB_KEY,$MB_PLEX_HOST,$MB_PLEX_PORT,$MB_PLEX_TOKEN,$MB_PLEX_MOVIES_SECTION,$MB_PLEX_SERIES_SECTION,$MB_ALEXA_TOKEN,$MB_ALEXA_SKILL_ID'
run_cmd chown "$SS_REAL_USER":"$SS_REAL_USER" "$MB_MEDIABOT_DIR/config.json"
run_cmd chmod 600 "$MB_MEDIABOT_DIR/config.json"

export MB_USER="$SS_REAL_USER" MB_HOME="$SS_REAL_HOME" MB_MEDIABOT_DIR
render_template "$SS_ROOT/templates/mediabot.service.tpl" /etc/systemd/system/mediabot.service \
    '$MB_USER,$MB_HOME,$MB_MEDIABOT_DIR'

run_cmd systemctl daemon-reload
run_cmd systemctl enable mediabot
run_cmd systemctl restart mediabot

answers_set "gemini_key" "$MB_GEMINI_KEY"
answers_set "tmdb_key" "$MB_TMDB_KEY"
answers_set "alexa_token" "$MB_ALEXA_TOKEN"
answers_set "alexa_skill_id" "$MB_ALEXA_SKILL_ID"
answers_set "mediabot_dir" "$MB_MEDIABOT_DIR"

ui_msg "MediaBot listo" "MediaBot ya está instalado y funcionando en el puerto 5000."
