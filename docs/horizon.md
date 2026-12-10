# Horizon integration (experimental)
Use a pinned official Horizon release from https://github.com/horizon-rust/horizon/releases and follow https://playhorizon.dev/docs/hosting to install and prepare game files from your own licensed copy. Do not redistribute Minecraft resources. Review the exact upstream revision's LGPL-3.0-or-later license and dependency notices before redistribution.

The owner must review and accept Minecraft's EULA themselves. Initialize the server with the official supervisor; keep online mode enabled and configure the whitelist. Set HORIZON_EXECUTABLE to the absolute path of the installed horizon-server and HORIZON_DIRECTORY to its initialized server directory.

Run python3 horizon_adapter.py status to query the supervisor, or python3 horizon_adapter.py run for foreground hosting. The adapter is separate from the generic REST process supervisor; do not run both supervisors on the same world. Use the official stop command and verify saves before restarting. The generic Nova Deploy single-binary installer is not suitable for the upstream multi-file archive.

The command construction is unit tested with mocked subprocesses; real engine compatibility, resource preparation and multiplayer gameplay are not yet tested.
