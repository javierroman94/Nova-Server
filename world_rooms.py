"""In-memory room admission model for TSÁCHI Worlds.

No sockets, relay, user authentication or persistence. A future trusted
transport must redeem tickets, check active membership, and disconnect
expired/revoked sessions. Never expose this object directly to untrusted HTTP.
"""
from dataclasses import dataclass, field
import hashlib
import hmac
import re
import secrets
import threading
import time
import unicodedata

ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
CODE_RE = re.compile(r"[A-HJ-NP-Z2-9]{12}")
VERSION_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._+-]{0,63}")
FINGERPRINT_RE = re.compile(r"[a-f0-9]{64}")


class RoomError(ValueError):
    """Invalid admission, configuration, or a room that is no longer available."""


def _digest(value):
    return hashlib.sha256(value.encode("utf-8")).digest()


def _secret():
    return secrets.token_urlsafe(32)


def _fingerprint(value):
    if value is not None and (not isinstance(value, str) or not FINGERPRINT_RE.fullmatch(value)):
        raise RoomError("invalid modpack fingerprint")
    return value


def _version(value):
    if not isinstance(value, str) or not VERSION_RE.fullmatch(value):
        raise RoomError("invalid Minecraft version")
    return value


@dataclass(frozen=True)
class RoomInfo:
    room_id: str
    title: str
    minecraft: str
    modpack_sha256: str | None
    public: bool
    guest_limit: int
    reserved_guests: int
    expires_in_seconds: int


@dataclass(frozen=True)
class CreatedRoom:
    info: RoomInfo
    code: str = field(repr=False)
    host_secret: str = field(repr=False)


@dataclass(frozen=True)
class GuestTicket:
    room_id: str
    ticket: str = field(repr=False)
    expires_in_seconds: int


@dataclass
class _Room:
    room_id: str
    title: str
    minecraft: str
    modpack_sha256: str | None
    public: bool
    guest_limit: int
    expires_at: float
    code_hash: bytes = field(repr=False)
    owner_hash: bytes = field(repr=False)
    pending: dict[bytes, float] = field(default_factory=dict, repr=False)
    active: set[str] = field(default_factory=set, repr=False)


class RoomRegistry:
    """Thread-safe reference model; codes are invitations, not game licenses."""
    MAX_TTL = 12 * 3600
    MAX_GUESTS = 64
    TICKET_TTL = 60

    def __init__(self, *, max_rooms=128, clock=time.monotonic):
        if type(max_rooms) is not int or not 1 <= max_rooms <= 1024:
            raise RoomError("invalid room limit")
        self._max_rooms = max_rooms
        self._clock = clock
        self._rooms = {}
        self._codes = {}
        self._lock = threading.RLock()

    def _prune(self, now):
        for room in list(self._rooms.values()):
            if room.expires_at <= now:
                self._remove(room)
            else:
                for key, deadline in list(room.pending.items()):
                    if deadline <= now:
                        del room.pending[key]

    def _remove(self, room):
        del self._rooms[room.room_id]
        self._codes.pop(room.code_hash, None)

    def _new_code(self):
        while True:
            raw = "".join(secrets.choice(ALPHABET) for _ in range(12))
            key = _digest(raw)
            if key not in self._codes:
                return "-".join(raw[i:i+4] for i in range(0, 12, 4)), key

    def _info(self, room, now):
        return RoomInfo(room.room_id, room.title, room.minecraft, room.modpack_sha256,
                        room.public, room.guest_limit, len(room.pending) + len(room.active),
                        max(0, int(room.expires_at - now)))

    def create(self, title, minecraft, *, public=False, guest_limit=4, ttl=3600,
               modpack_sha256=None):
        if (not isinstance(title, str) or not 1 <= len(title) <= 64 or not title.strip()
                or any(unicodedata.category(ch).startswith("C") for ch in title)):
            raise RoomError("invalid room title")
        _version(minecraft)
        _fingerprint(modpack_sha256)
        if type(public) is not bool or type(guest_limit) is not int or not 1 <= guest_limit <= self.MAX_GUESTS:
            raise RoomError("invalid room visibility or guest limit")
        if type(ttl) is not int or not 60 <= ttl <= self.MAX_TTL:
            raise RoomError("invalid room lifetime")
        with self._lock:
            now = self._clock()
            self._prune(now)
            if len(self._rooms) >= self._max_rooms:
                raise RoomError("room limit reached")
            room_id = secrets.token_urlsafe(16)
            while room_id in self._rooms:
                room_id = secrets.token_urlsafe(16)
            code, code_hash = self._new_code()
            owner = _secret()
            room = _Room(room_id, title.strip(), minecraft, modpack_sha256, public,
                         guest_limit, now + ttl, code_hash, _digest(owner))
            self._rooms[room_id] = room
            self._codes[code_hash] = room_id
            return CreatedRoom(self._info(room, now), code, owner)

    def public_rooms(self):
        with self._lock:
            now = self._clock()
            self._prune(now)
            return tuple(self._info(room, now) for room in self._rooms.values() if room.public)

    def _owned(self, room_id, host_secret):
        room = self._rooms.get(room_id)
        if (room is None or not isinstance(host_secret, str) or len(host_secret) > 128
                or not hmac.compare_digest(room.owner_hash, _digest(host_secret))):
            raise RoomError("host authorization failed")
        return room

    def rotate_code(self, room_id, host_secret):
        """Revoke the old code and pending tickets; active members stay connected."""
        with self._lock:
            self._prune(self._clock())
            room = self._owned(room_id, host_secret)
            code, key = self._new_code()
            del self._codes[room.code_hash]
            room.code_hash = key
            self._codes[key] = room_id
            room.pending.clear()
            return code

    def close(self, room_id, host_secret):
        with self._lock:
            self._prune(self._clock())
            self._remove(self._owned(room_id, host_secret))

    def _reserve(self, room, minecraft, modpack_sha256, now):
        if room is None:
            raise RoomError("room unavailable")
        if room.minecraft != _version(minecraft) or room.modpack_sha256 != _fingerprint(modpack_sha256):
            raise RoomError("incompatible Minecraft version or modpack")
        if len(room.pending) + len(room.active) >= room.guest_limit:
            raise RoomError("room full")
        ticket = _secret()
        while _digest(ticket) in room.pending:
            ticket = _secret()
        deadline = min(now + self.TICKET_TTL, room.expires_at)
        room.pending[_digest(ticket)] = deadline
        return GuestTicket(room.room_id, ticket, int(deadline - now))

    def join_by_code(self, code, minecraft, *, modpack_sha256=None):
        if not isinstance(code, str) or len(code) > 14 or not code.isascii():
            raise RoomError("room unavailable")
        raw = code.upper().replace("-", "")
        if not CODE_RE.fullmatch(raw):
            raise RoomError("room unavailable")
        with self._lock:
            now = self._clock()
            self._prune(now)
            room = self._rooms.get(self._codes.get(_digest(raw)))
            return self._reserve(room, minecraft, modpack_sha256, now)

    def join_public(self, room_id, minecraft, *, modpack_sha256=None):
        with self._lock:
            now = self._clock()
            self._prune(now)
            room = self._rooms.get(room_id)
            return self._reserve(room if room and room.public else None,
                                 minecraft, modpack_sha256, now)

    def redeem(self, room_id, ticket):
        """Trusted transport only: consume a one-time ticket and reserve an active slot."""
        with self._lock:
            now = self._clock()
            self._prune(now)
            room = self._rooms.get(room_id)
            if room is None or not isinstance(ticket, str) or len(ticket) > 128:
                raise RoomError("invalid or expired ticket")
            key = _digest(ticket)
            if key not in room.pending:
                raise RoomError("invalid or expired ticket")
            del room.pending[key]
            member = secrets.token_urlsafe(24)
            while member in room.active:
                member = secrets.token_urlsafe(24)
            room.active.add(member)
            return member

    def is_active(self, room_id, member):
        with self._lock:
            self._prune(self._clock())
            room = self._rooms.get(room_id)
            return room is not None and member in room.active

    def disconnect(self, room_id, member):
        """Trusted transport only: release a guest slot."""
        with self._lock:
            self._prune(self._clock())
            room = self._rooms.get(room_id)
            if room is None or member not in room.active:
                return False
            room.active.remove(member)
            return True
