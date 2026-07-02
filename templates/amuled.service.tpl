# /etc/systemd/system/amuled.service
[Unit]
Description=aMule Daemon
After=network.target

[Service]
Type=simple
User=${MB_USER}
Group=${MB_USER}
ExecStart=/usr/bin/amuled
Restart=always

[Install]
WantedBy=multi-user.target
