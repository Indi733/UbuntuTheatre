#!/bin/bash
# Pantalla de bienvenida. Se ejecuta con "source" desde install.sh.

ui_msg "Bienvenido" "Este asistente va a dejar este Ubuntu Server igual que tu otro servidor de casa: con qBittorrent, aMule, Plex y MediaBot (el chat para pedir descargas) funcionando.

Te iré haciendo preguntas sencillas paso a paso (rutas de carpetas, contraseñas que tú elijas, claves de algunos servicios) y te explicaré para qué sirve cada una y, si hace falta, cómo conseguirla.

Al final te enseñaré las direcciones exactas para entrar a cada herramienta desde el móvil o el ordenador, y qué es Tailscale por si quieres entrar también desde fuera de casa.

No necesitas saber nada de informática para seguirlo: solo ve leyendo cada pantalla."

if ! ui_yesno "¿Empezamos?" "¿Quieres continuar con la instalación?

Se van a instalar programas y crear servicios en este ordenador. Nada de esto afecta a tu otro PC."; then
    clear
    echo "Instalación cancelada. No se ha cambiado nada."
    exit 0
fi
