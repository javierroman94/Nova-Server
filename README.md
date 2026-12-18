# TSÁCHI Server

Experimental TSÁCHI administration service (legacy implementation) for externally installed Minecraft server engines. This repository does not contain Horizon or Minecraft assets.

**Compatibility:** configuration uses `TSACHI_*` variables. The legacy `NOVA_*` names are still accepted when the new one is not set. The linked Alpha release predates rebranding.

## Development
Run `python3 -m unittest discover -v` and `TSACHI_TOKEN=<random-secret> python3 server.py`. The API binds to localhost by default. Use a TLS reverse proxy for remote access.

## API
GET /health (liveness), GET /mods (Bearer token). Mods are inventoried, not executed or automatically downloaded. Authenticated GET /status and POST /start, /stop, /restart control an externally installed executable. Set TSACHI_ENGINE to its absolute path and TSACHI_WORLD to an existing writable working directory. Shutdown sends SIGTERM, waits TSACHI_STOP_TIMEOUT seconds (25 by default) and only then sends SIGKILL; stopping the service or the container also stops the engine this way; verify engine-specific graceful shutdown before using real worlds. The API must not be exposed publicly without TLS and access controls.

## Licensing
Historical original NOVA PX code; no distribution license granted yet. Preserve attribution and obtain redistribution permission before publication. Verify upstream Horizon license at the exact revision before redistribution. No Mojang assets included.

## Offline mod staging
Run `python3 mod_manager.py /path/to/staging trusted.hmod SHA256` with an independently verified digest. Files are not activated automatically; review compatibility, provenance and engine-specific permissions before moving into the live mods directory while the engine is stopped. A matching digest is not a safety guarantee.

## Web administration
Open http://127.0.0.1:8080/ after starting TSÁCHI Server. Enter the configured TSACHI_TOKEN. The panel controls the generic process supervisor, not the separate Horizon adapter. Use only on a trusted local connection or behind a secured TLS proxy. Do not expose the experimental API directly to the internet.

## Metrics and offline backups
Authenticated GET /metrics reports resident memory in bytes and cumulative CPU seconds for the managed Linux process (not CPU percentage, TPS, or child processes). POST /backup creates a local archive in TSACHI_BACKUPS (default /data/backups) only when the managed engine is stopped. Ensure no external process writes the world and verify graceful shutdown first. The backup directory must be writable, outside the world, and monitored for free space. No scheduled retention, remote restore endpoint or off-site copy is included.

### Offline restore (new directory only)

Stop the managed engine and ensure no external process uses the destination. Verify the snapshot came from a trusted source, then run:

```sh
python3 restore.py /data/backups/world-EXAMPLE.tar.gz /data/recovered-world
```

The destination must not exist, must be outside the active world and backup directory, and its parent must be operator-controlled. Run as the account that will read the recovery (UID 65532 in the container, or arrange ownership/permissions on the host); recovered directories are private (0700). The tool checks gzip integrity and tar end blocks, and rejects unsafe paths, special files, links, duplicate members and excessive declared extraction size/member counts (defaults: 64 GiB and 100,000). Limits can be adjusted with `--max-bytes` and `--max-members`. It restores only to a separate directory, never switches the active world, and removes the new directory on ordinary extraction failure. A forced process kill or power loss can leave a partial directory: do not start an engine from it. Inspect the recovered files and validate them in an isolated server before manually switching worlds. This is not yet a real Minecraft world recovery certification.

## Ecosistema TSÁCHI

Proyecto independiente de Javier Román, Ecuador. No es una actualización oficial de NOVA PX.

| Repositorio | Función | Estado |
|---|---|---|
| [TSÁCHI Launcher](https://github.com/javierroman94/Tsachi-Launcher) | Launcher, núcleo Rust, perfiles y mods | Desarrollo |
| [TSÁCHI Client](https://github.com/javierroman94/Tsachi-Client) | Cliente Fabric, HUD y módulos | Base heredada; migración |
| [TSÁCHI Server](https://github.com/javierroman94/Tsachi-Server) | Administración local de motores, métricas y respaldos | Alpha experimental |
| [TSÁCHI Deploy](https://github.com/javierroman94/Tsachi-Deploy) | Instalación, integridad y rollback de binarios | Alpha experimental |

TSÁCHI Core API, Bridge, servicios independientes y red multijugador son objetivos de desarrollo, no servicios de producción confirmados. Horizon es un motor externo cuya compatibilidad completa aún debe validarse. Las versiones publicadas anteriormente mantienen su nombre e historial. Consulta [la política de migración](docs/IDENTITY-MIGRATION.md).

## Descargas históricas y estado Alpha

[v0.1.0-alpha](https://github.com/javierroman94/Tsachi-Server/releases/tag/v0.1.0-alpha): imagen Docker comprimida y archivo SHA256SUMS. Verifica ambos antes de cargar con `docker load -i container.tar.gz`. No incluye el motor Minecraft ni recursos del juego. No es un servidor listo para producción. Consulta [despliegue](docs/deployment.md) e [integración Horizon](docs/horizon.md). El modo Horizon tiene operaciones de escritura deshabilitadas mientras se valida el motor real.
