#!/bin/bash
# Wrappers sencillos sobre whiptail. Todas las funciones devuelven el texto
# introducido por el usuario en stdout (echo), listo para usar en $(ui_input ...).

WT_BACKTITLE="UbuntuTheatre — Asistente de instalación de tu cine en casa"

ui_msg() {
    local title="$1" text="$2"
    whiptail --backtitle "$WT_BACKTITLE" --title "$title" --msgbox "$text" 18 74
}

# ui_yesno <título> <pregunta>  — devuelve estado 0 (sí) o 1 (no)
ui_yesno() {
    local title="$1" text="$2"
    whiptail --backtitle "$WT_BACKTITLE" --title "$title" --yesno "$text" 15 74
}

# ui_input <título> <pregunta> [valor_por_defecto]
ui_input() {
    local title="$1" text="$2" default="${3:-}"
    whiptail --backtitle "$WT_BACKTITLE" --title "$title" --inputbox "$text" 12 74 "$default" 3>&1 1>&2 2>&3
}

# ui_password <título> <pregunta>
ui_password() {
    local title="$1" text="$2"
    whiptail --backtitle "$WT_BACKTITLE" --title "$title" --passwordbox "$text" 12 74 3>&1 1>&2 2>&3
}

# ui_password_confirm <título> <pregunta> — pide la contraseña dos veces y
# repite hasta que coincidan; útil porque no se ve lo que se teclea.
ui_password_confirm() {
    local title="$1" text="$2" p1 p2
    while true; do
        p1="$(ui_password "$title" "$text")"
        p2="$(ui_password "$title" "Repite la misma contraseña para confirmarla:")"
        if [ "$p1" != "$p2" ] || [ -z "$p1" ]; then
            ui_msg "No coincide" "Las dos contraseñas no son iguales (o está vacía). Vamos a intentarlo otra vez."
            continue
        fi
        case "$p1" in
            *'"'*|*'\'*)
                ui_msg "Caracter no permitido" 'Por sencillez, evita usar las comillas dobles (") o la barra invertida (\) en la contraseña. Elige otra, por favor.'
                continue
                ;;
        esac
        echo "$p1"
        return 0
    done
}

# ui_checklist <título> <texto> <tag1> <descripcion1> <ON|OFF> [tag2 desc2 estado2 ...]
# Devuelve los tags elegidos separados por espacio.
ui_checklist() {
    local title="$1" text="$2"
    shift 2
    whiptail --backtitle "$WT_BACKTITLE" --title "$title" --checklist "$text" 20 74 10 "$@" 3>&1 1>&2 2>&3
}

ui_menu() {
    local title="$1" text="$2"
    shift 2
    whiptail --backtitle "$WT_BACKTITLE" --title "$title" --menu "$text" 18 74 8 "$@" 3>&1 1>&2 2>&3
}
