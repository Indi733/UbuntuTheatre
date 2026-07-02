#!/bin/bash
# Paquetes base que necesita el propio asistente y todo lo que instalará después.
# Se ejecuta con "source" desde install.sh (whiptail ya está garantizado por install.sh).

ui_msg "Preparando el sistema" "Voy a actualizar la lista de paquetes de Ubuntu e instalar algunas herramientas pequeñas que necesito para el resto de la instalación (no son las herramientas finales, son solo utilidades internas).

Esto puede tardar uno o dos minutos."

log "Actualizando índices de apt"
run_cmd apt-get update -qq

apt_install_quiet jq curl unzip gettext-base ca-certificates gnupg rsync python3 python3-pip

log "Paquetes base instalados"
