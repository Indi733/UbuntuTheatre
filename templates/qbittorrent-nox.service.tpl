[Unit]
Description=qBittorrent Command Line Client
After=network.target
[Service]
Type=forking
User=${MB_USER}
Group=${MB_USER}
UMask=022
ExecStart=/usr/bin/qbittorrent-nox -d --webui-port=8080
Restart=on-failure
[Install]
WantedBy=multi-user.target
