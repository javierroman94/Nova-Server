# Local container deployment
Create data/world, grant UID 65532 write access to world data, install a verified engine under data/current/server using TSÁCHI Deploy, and copy .env.example to .env. Replace the placeholder with a random token (for example openssl rand -hex 32). Run docker compose up --build. The API is published only on host loopback. Minecraft networking, assets, graceful shutdown and engine configuration require engine-specific validation. Never expose the administration API without TLS and access controls.


> The current scripts and templates retain legacy identifiers for compatibility. Use a new, independent deployment root and credentials; see [identity migration](IDENTITY-MIGRATION.md).
