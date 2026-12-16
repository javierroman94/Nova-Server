# NOVA Host — local hosting MVP (experimental)

NOVA Host is a proposed local-hosting mode in Nova Server, not a new remote hosting service. This first CLI creates isolated Minecraft Java server directories on the user's own PC. Nova Deploy remains responsible for remote installation and updates.

## Try the MVP

Requires Python 3.11+, a compatible Java executable, and a manually obtained, trusted Vanilla or Paper server JAR. No game binaries are bundled or downloaded. Verify SHA-256 against a trusted source independently; a matching digest alone does not establish trust. Minecraft's EULA applies: https://www.minecraft.net/eula

Create an existing, private user-owned directory to hold instances. Example on Linux:

```sh
mkdir -p "$HOME/nova-host"
python3 nova_host.py --root "$HOME/nova-host" create friends --kind vanilla --ram 2048 --port 25565 --jar /absolute/path/server.jar --sha256 VERIFIED_SHA256
```

Replace VERIFIED_SHA256 with the actual trusted digest. On Windows use `py -3` and absolute Windows paths in quotes. Choose RAM according to available memory and Java according to the game version; the tool validates ranges but does not detect requirements or available memory.

Review the EULA. Only if you independently accept it, edit the new instance's eula.txt yourself to set eula=true. NOVA never accepts on your behalf.

```sh
python3 nova_host.py --root "$HOME/nova-host" start friends --java /absolute/path/to/java
```

The server runs in the foreground. Use the Minecraft console to allow players (`whitelist add PLAYER`) and shut it down with `stop`. Keep the host PC awake. A running marker prevents concurrent CLI starts; after a crash, verify no Java server is running for this instance before removing a stale marker manually. Do not use shared or untrusted writable directories. The local user and supplied executable/JAR must be trusted.

Default settings: loopback-only, official online authentication, whitelist enabled, RCON and query disabled. The CLI validates these settings and JAR integrity again before starting. No public port, tunnel, firewall rule, or router modification is performed. Local Minecraft clients can use 127.0.0.1 and the chosen port after the server starts. Use distinct ports for simultaneous instances.

## Local administration panel

After creating an instance and independently reviewing the EULA, configure these variables in your own local shell:

```sh
export NOVA_MODE=host
export NOVA_HOST_ROOT="$HOME/nova-host"
export NOVA_HOST_NAME=friends
export NOVA_HOST_JAVA=/absolute/path/to/java
export NOVA_BIND=127.0.0.1
export NOVA_TOKEN="$(python3 -c 'import secrets; print(secrets.token_urlsafe(32))')"
python3 server.py
```

Use your generated token in the panel at http://127.0.0.1:8080/. Do not share the token or proxy the admin panel. Host mode rejects non-loopback binding. One selected instance per panel; choose a separate management port for another instance. Start, Stop and Restart are available, together with a bounded read-only console and existing Linux process metrics. The log may contain player data; keep it local. Stop sends Minecraft's stop command and waits up to 30 seconds; on timeout the process and marker remain and the operator must investigate. No arbitrary console commands, player edits, host-mode backups, automatic restart or public tunnels yet. For initial whitelist setup use the original foreground console before starting the panel. Do not run both simultaneously.

The test suite includes a synthetic real JVM program (if a JDK is installed), including authenticated HTTP start/stop, console output and exit status. It does not run Minecraft or accept its EULA.

## Roadmap and release gates

- [x] Local instance directory, verified JAR copy, safe launch arguments, manual EULA, foreground console, basic unit tests.
- [ ] Validate real Vanilla/Paper startup on Windows and Linux; confirm clean world saving and restart.
- [x] Single-instance authenticated local panel with start, graceful stop, restart, bounded logs and existing Linux process metrics.
- [ ] Validate graceful world saving, crash recovery and multi-instance management with real Minecraft.
- [ ] Version catalog plus official metadata and provenance checks; resolve compatible Java runtime; add Fabric/NeoForge separately.
- [ ] Launcher UI: local instance list, creation wizard, console, mods and player controls with original NOVA styling.
- [ ] Opt-in Nova Connect: assess Playit.gg agent terms, trust and licensing; user explicitly chooses public exposure. Do not proxy administration APIs. Keep online-mode and whitelist enabled; allow revocation and expose tunnel state.
- [ ] Backups and verified restoration of stopped worlds; retention policy.
- [ ] Nova Deploy integration for remote Docker/Pterodactyl/Calagopus, with separate machine boundaries and credentials.
- [ ] Consider Android, client optimizations and optional store as separate projects only after desktop host reliability.

No hosted infrastructure, production deployment, Playit integration or launcher UI in this MVP. Tests use synthetic fixtures and real child processes including a synthetic JVM JAR where available, not a real Minecraft server. Engine support is not yet certified.

## References

- https://www.minecraft.net/en-us/download/server
- https://www.minecraft.net/eula
- https://playit.gg/ (future optional service)
