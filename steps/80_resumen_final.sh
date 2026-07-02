#!/bin/bash
# Pantalla final: explica cómo entrar a cada herramienta, deja un recordatorio
# guardado, y lo vuelve a mostrar cada vez que alguien inicie sesión (MOTD).
# Se ejecuta con "source" desde install.sh.

MB_LAN_IP="$(detect_lan_ip)"
TS_ACTIVO="$(answers_get tailscale_activo no)"
TS_IP=""
[ "$TS_ACTIVO" = "si" ] && TS_IP="$(tailscale ip -4 2>/dev/null)"

RESUMEN_FILE="$(mktemp)"
{
    echo "TUS HERRAMIENTAS — cómo entrar y con qué usuario/contraseña"
    echo "=============================================================="
    echo
    echo "Desde cualquier móvil, tablet u ordenador conectado a TU MISMA WIFI de casa,"
    echo "escribe estas direcciones en el navegador:"
    echo
    echo "· qBittorrent (descargas por torrent)"
    echo "    http://$MB_LAN_IP:8080"
    echo "    usuario: $(answers_get qbit_user)   contraseña: $(answers_get qbit_pass)"
    echo
    echo "· aMule (buscador eMule)"
    echo "    http://$MB_LAN_IP:4711"
    echo "    contraseña: $(answers_get amule_pass)"
    echo
    echo "· Plex (ver tus películas y series)"
    echo "    http://$MB_LAN_IP:32400/web"
    echo "    (con tu cuenta de Plex)"
    echo
    echo "· MediaBot (el chat para pedir descargas)"
    echo "    http://$MB_LAN_IP:5000"
    echo
    if [ "$TS_ACTIVO" = "si" ] && [ -n "$TS_IP" ]; then
        echo "DESDE FUERA DE CASA (con Tailscale instalado en tu móvil/portátil):"
        echo "usa esta IP en vez de la de arriba: $TS_IP"
        echo
    fi
    echo "Este mismo texto se guarda en: $SS_REAL_HOME/mis-herramientas.txt"
    echo "y también aparece cada vez que inicies sesión en este servidor."
} > "$RESUMEN_FILE"

if [ "$DRY_RUN" != "true" ]; then
    cp "$RESUMEN_FILE" "$SS_REAL_HOME/mis-herramientas.txt"
    chown "$SS_REAL_USER":"$SS_REAL_USER" "$SS_REAL_HOME/mis-herramientas.txt"
    chmod 600 "$SS_REAL_HOME/mis-herramientas.txt"
fi

whiptail --backtitle "$WT_BACKTITLE" --title "Todo listo" --scrolltext --textbox "$RESUMEN_FILE" 24 78
rm -f "$RESUMEN_FILE"

# --- Mensaje al iniciar sesión (MOTD): mismas direcciones, sin contraseñas ---
# (las contraseñas solo están en mis-herramientas.txt, que solo puede leer el propio usuario)
if [ "$DRY_RUN" = "true" ]; then
    echo "[SIMULADO] instalar mensaje de bienvenida en /etc/update-motd.d/99-servidor-info"
else
    cat > /etc/update-motd.d/99-servidor-info <<MOTDEOF
#!/bin/bash
IP="\$(ip -4 route get 1.1.1.1 2>/dev/null | awk '{for(i=1;i<=NF;i++) if (\$i=="src") print \$(i+1)}')"
echo
echo "Tus herramientas en esta WiFi:"
echo "  qBittorrent -> http://\$IP:8080   (usuario: $(answers_get qbit_user))"
echo "  aMule       -> http://\$IP:4711"
echo "  Plex        -> http://\$IP:32400/web"
echo "  MediaBot    -> http://\$IP:5000"
if command -v tailscale >/dev/null 2>&1 && tailscale ip -4 >/dev/null 2>&1; then
    echo "  Desde fuera de casa (Tailscale) -> \$(tailscale ip -4)"
fi
echo "  (contraseñas guardadas en ~/mis-herramientas.txt)"
echo
MOTDEOF
    chmod 755 /etc/update-motd.d/99-servidor-info
    log "MOTD instalado en /etc/update-motd.d/99-servidor-info"
fi

ui_msg "Instalación terminada" "Todo está instalado y funcionando. Puedes volver a ejecutar este asistente cuando quieras (por ejemplo si conectas un disco nuevo o quieres cambiar una contraseña); las respuestas que ya diste se recordarán."
