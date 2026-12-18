# TSÁCHI Worlds — reference room model (phase A)

Track the product work in [Tsachi-Launcher #8](https://github.com/javierroman94/Tsachi-Launcher/issues/8).
This implementation is an in-memory Python module with no network endpoints.
It **does not yet allow two Minecraft games to connect**, expose a LAN world,
start a server, provide a relay, or authenticate a Minecraft account.

## Local API contract

- `RoomRegistry.create(title, minecraft, public=False, guest_limit=4, ttl=3600, modpack_sha256=None)`
  creates a private room by default. The returned host secret controls rotation
  and closing; the invitation code grants admission only.
- `public_rooms()` returns opt-in discoverable room metadata only, not codes,
  secrets, IP addresses or network endpoints.
- `join_by_code(...)` and `join_public(...)` issue a room-bound single-use
  ticket for up to 60 seconds. The declared Minecraft version and modpack
  fingerprint must match; this does not calculate or authenticate mod hashes.
- A future trusted transport calls `redeem(room_id, ticket)` to consume a ticket,
  checks `is_active` before forwarding traffic and while a session is open,
  and calls `disconnect` to free the slot.
- `rotate_code` invalidates old code and pending tickets, not active members.
  `close` invalidates all tickets and memberships. Room expiry has the same
  effect; the transport must actually terminate corresponding connections.
- Reservations and active guests count against capacity. State is lost on
  process restart. Codes and host/ticket secrets are capability credentials;
  never log, serialize to public listings, or place them in URL query strings.

## Next phases and deployment gate

The future API must authenticate hosts and enforce per-user/IP admission and
creation limits, avoid leaking secrets, validate all JSON types/lengths,
use TLS, separate administrative endpoints from guest admission, and protect
private data. The relay must accept only game traffic for authorized rooms,
verify/revoke short-lived tickets, disconnect expired members, and isolate
worlds. The launcher must independently verify game entitlement and actual
modpack compatibility. Public room listing is opt-in; no hosting IP should be
published. Network transport, persistence, accounts, rate limiting, abuse
moderation, and cross-device tests are pending. No paid infrastructure has
been provisioned, and this module is not enabled by the existing Server API.

Run `python3 -m unittest test_world_rooms -v` for synthetic model tests.
