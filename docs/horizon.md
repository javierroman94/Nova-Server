# Horizon integration (experimental)
Use a pinned official Horizon release from https://github.com/horizon-rust/horizon/releases and follow https://playhorizon.dev/docs/hosting to install and prepare game files from your own licensed copy. Do not redistribute Minecraft resources. Review the exact upstream revision's LGPL-3.0-or-later license and dependency notices before redistribution.

The owner must review and accept Minecraft's EULA themselves. Initialize the server with the official supervisor; keep online mode enabled and configure the whitelist. Set HORIZON_EXECUTABLE to the absolute path of the installed horizon-server and HORIZON_DIRECTORY to its initialized server directory.

Run python3 horizon_adapter.py status to query the supervisor, or python3 horizon_adapter.py run for foreground hosting. The adapter is separate from the generic REST process supervisor; do not run both supervisors on the same world. Use the official stop command and verify saves before restarting. The generic TSÁCHI Deploy single-binary installer is not suitable for the upstream multi-file archive.

The command construction is unit tested with mocked subprocesses; real engine compatibility, resource preparation and multiplayer gameplay are not yet tested.

## Native API mode
Run TSÁCHI Server on the same host/network namespace as the initialized, already running Horizon supervisor. Set TSACHI_MODE=horizon, HORIZON_API_ADDRESS=http://127.0.0.1:PORT and HORIZON_API_TOKEN from the official local API configuration, plus a separate TSACHI_TOKEN. Never commit tokens. The REST layer forwards only read operations for status, players, mods and metrics. Native mutations and generic backups are disabled until validated against a real engine. The web panel displays native JSON responses without assuming their schema and obtains permitted actions from /capabilities. If stopping the supervisor makes the API unavailable, restart it using the official service manager. Default bridge-network Docker Compose is not compatible with a host-loopback upstream; use a same-host process for testing. No real Horizon integration test has been run.
