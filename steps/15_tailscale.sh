#!/bin/bash
# Instala y explica Tailscale. Solo se ejecuta si el usuario lo marcó en la
# lista inicial de componentes a instalar.

ui_msg "¿Qué es Tailscale?" "Tailscale crea una red privada entre tus dispositivos (el móvil, tu portátil, este servidor...).

Gracias a ella podrás entrar a qBittorrent, aMule, Plex y MediaBot desde fuera de tu casa (por ejemplo desde la calle o de viaje) exactamente igual que si estuvieras conectado a tu WiFi — sin tener que tocar nada del router.

Es gratis para uso personal. Ahora lo voy a instalar y te pediré que inicies sesión una vez desde un navegador."

if command -v tailscale >/dev/null 2>&1 && tailscale ip -4 >/dev/null 2>&1; then
    ui_msg "Tailscale ya está listo" "Este servidor ya está conectado a tu red Tailscale, no hace falta hacer nada más aquí."
else
    log "Instalando Tailscale"
    if [ "$DRY_RUN" = "true" ]; then
        echo "[SIMULADO] instalar Tailscale y ejecutar 'tailscale up'"
    else
        curl -fsSL https://tailscale.com/install.sh | sh >> "$LOG_FILE" 2>&1

        TS_LOG="$(mktemp)"
        tailscale up --timeout=180s > "$TS_LOG" 2>&1 &
        TS_PID=$!

        # Esperar a que aparezca la URL de autenticación en el log (máx 20s)
        TS_URL=""
        for _ in $(seq 1 20); do
            TS_URL="$(grep -oE 'https://login\.tailscale\.com/[^ ]+' "$TS_LOG" | head -1)"
            [ -n "$TS_URL" ] && break
            sleep 1
        done

        if [ -n "$TS_URL" ]; then
            ui_msg "Un último paso para Tailscale" "Abre esta dirección en el navegador de cualquier dispositivo (el móvil vale) e inicia sesión con tu cuenta de Google, Microsoft o GitHub:

$TS_URL

Pulsa Aceptar aquí cuando ya hayas iniciado sesión — el asistente esperará a que termines."
        fi

        wait "$TS_PID"
        if tailscale ip -4 >/dev/null 2>&1; then
            log "Tailscale conectado correctamente"
        else
            ui_msg "Tailscale no se conectó" "No pasa nada: puedes intentarlo más tarde ejecutando en una terminal:

sudo tailscale up

El resto de la instalación va a continuar igualmente."
        fi
        rm -f "$TS_LOG"
    fi
fi

# Guardamos si quedó activo, para que el resumen final sepa si debe mostrar su IP.
if command -v tailscale >/dev/null 2>&1 && tailscale ip -4 >/dev/null 2>&1; then
    answers_set "tailscale_activo" "si"
else
    answers_set "tailscale_activo" "no"
fi
