# Start the server with your session

## Linux (systemd)

Save as `~/.config/systemd/user/bonjourr-widgets.service`, with your own path:

```ini
[Unit]
Description=bonjourr-widgets

[Service]
ExecStart=/usr/bin/python3 %h/bonjourr-widgets/example.py
Restart=on-failure

[Install]
WantedBy=default.target
```

Then `systemctl --user enable --now bonjourr-widgets`.

## macOS and Windows

Any way of running `python3 example.py` at login works: a Login Item on macOS, a shortcut in the Startup folder on Windows (`shell:startup`).
