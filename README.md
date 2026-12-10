# Nova Server

Experimental NOVA PX administration service for externally installed Minecraft server engines. This repository does not contain Horizon or Minecraft assets.

## Development
Run `python3 -m unittest discover -v` and `NOVA_TOKEN=<random-secret> python3 server.py`. The API binds to localhost by default. Use a TLS reverse proxy for remote access.

## API
GET /health (liveness), GET /mods (Bearer token). Mods are inventoried, not executed or automatically downloaded. Engine lifecycle integration is pending.

## Licensing
Original NOVA PX code; no distribution license granted yet. Verify upstream Horizon license at the exact revision before redistribution. No Mojang assets included.
