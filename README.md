# Nova Server

Experimental NOVA PX administration service for externally installed Minecraft server engines. This repository does not contain Horizon or Minecraft assets.

## Development
Run `python3 -m unittest discover -v` and `NOVA_TOKEN=<random-secret> python3 server.py`. The API binds to localhost by default. Use a TLS reverse proxy for remote access.

## API
GET /health (liveness), GET /mods (Bearer token). Mods are inventoried, not executed or automatically downloaded. Authenticated GET /status and POST /start, /stop, /restart control an externally installed executable. Set NOVA_ENGINE to its absolute path and NOVA_WORLD to an existing writable working directory. Shutdown sends SIGTERM then SIGKILL after 15 seconds; verify engine-specific graceful shutdown before using real worlds. The API must not be exposed publicly without TLS and access controls.

## Licensing
Original NOVA PX code; no distribution license granted yet. Verify upstream Horizon license at the exact revision before redistribution. No Mojang assets included.

## Offline mod staging
Run `python3 mod_manager.py /path/to/staging trusted.hmod SHA256` with an independently verified digest. Files are not activated automatically; review compatibility, provenance and engine-specific permissions before moving into the live mods directory while the engine is stopped. A matching digest is not a safety guarantee.

## Web administration
Open http://127.0.0.1:8080/ after starting Nova Server. Enter the configured NOVA_TOKEN. The panel controls the generic process supervisor, not the separate Horizon adapter. Use only on a trusted local connection or behind a secured TLS proxy. Do not expose the experimental API directly to the internet.

## Metrics and offline backups
Authenticated GET /metrics reports resident memory in bytes and cumulative CPU seconds for the managed Linux process (not CPU percentage, TPS, or child processes). POST /backup creates a local archive in NOVA_BACKUPS (default /data/backups) only when the managed engine is stopped. Ensure no external process writes the world and verify graceful shutdown first. The backup directory must be writable, outside the world, and monitored for free space. No scheduled retention, restore endpoint or off-site copy is included. Test restoration separately before trusting backups.
