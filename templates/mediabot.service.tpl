[Unit]
Description=MediaBot - Asistente de descargas de peliculas y series
After=network.target plexmediaserver.service qbittorrent-nox.service
Wants=network.target

[Service]
Type=simple
User=${MB_USER}
WorkingDirectory=${MB_MEDIABOT_DIR}
Environment=PATH=${MB_HOME}/.local/bin:/usr/local/bin:/usr/bin:/bin
ExecStart=/usr/bin/python3 ${MB_MEDIABOT_DIR}/app.py
Restart=on-failure
RestartSec=5

[Install]
WantedBy=multi-user.target
