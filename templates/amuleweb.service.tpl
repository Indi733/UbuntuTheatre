# /etc/systemd/system/amuleweb.service
[Unit]
Description=aMule Web Server
After=network.target amuled.service
Requires=amuled.service

[Service]
Type=simple
User=${MB_USER}
Group=${MB_USER}
ExecStart=/usr/bin/amuleweb --password=${MB_AMULE_PASS}
Restart=always

[Install]
WantedBy=multi-user.target
