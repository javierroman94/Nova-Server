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

## Roadmap and release gates

- [x] Local instance directory, verified JAR copy, safe launch arguments, manual EULA, foreground console, basic unit tests.
- [ ] Validate real Vanilla/Paper startup on Windows and Linux; confirm clean world saving and restart.
- [ ] Integrate process lifecycle, metrics and logs with the existing authenticated Nova Server panel; graceful stop and crash recovery.
- [ ] Version catalog plus official metadata and provenance checks; resolve compatible Java runtime; add Fabric/NeoForge separately.
- [ ] Launcher UI: local instance list, creation wizard, console, mods and player controls with original NOVA styling.
- [ ] Opt-in Nova Connect: assess Playit.gg agent terms, trust and licensing; user explicitly chooses public exposure. Do not proxy administration APIs. Keep online-mode and whitelist enabled; allow revocation and expose tunnel state.
- [ ] Backups and verified restoration of stopped worlds; retention policy.
- [ ] Nova Deploy integration for remote Docker/Pterodactyl/Calagopus, with separate machine boundaries and credentials.
- [ ] Consider Android, client optimizations and optional store as separate projects only after desktop host reliability.

No hosted infrastructure, production deployment, Playit integration or launcher UI in this MVP. The unit tests use fixtures and a mocked subprocess, not a real Minecraft server. Engine support is not yet certified.

## References

- https://www.minecraft.net/en-us/download/server
- https://www.minecraft.net/eula
- https://playit.gg/ (future optional service)
