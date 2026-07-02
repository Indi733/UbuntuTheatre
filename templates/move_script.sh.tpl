#!/bin/bash
# Generado por el asistente de instalación. Mueve los archivos terminados de
# ${MB_MOVE_SOURCE} a ${MB_MOVE_DEST} cada pocos minutos (ver crontab).

exec 9> "${MB_MOVE_LOCKFILE}"
if ! flock -n 9; then
    echo "$(date): Script is already running. Exiting."
    exit 1
fi

SOURCE="${MB_MOVE_SOURCE}"
DEST="${MB_MOVE_DEST}"

# Si no hay nada que mover, salir SIN tocar el disco externo
# (así puede dormirse cuando está inactivo)
mapfile -t FILES < <(find "$SOURCE" -type f -mmin +10 2>/dev/null)
[ ${#FILES[@]} -eq 0 ] && exit 0

mkdir -p "$DEST"

for FILE in "${FILES[@]}"; do
    [ -f "$FILE" ] || continue

    REL_PATH="${FILE#$SOURCE/}"
    DEST_PATH="$DEST/$REL_PATH"

    mkdir -p "$(dirname "$DEST_PATH")"

    mv "$FILE" "$DEST_PATH"
    echo "$(date): Moved $FILE -> $DEST_PATH"
done

# Clean up empty directories in source
find "$SOURCE" -mindepth 1 -type d -empty -delete
