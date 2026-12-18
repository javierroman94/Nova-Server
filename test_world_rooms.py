import concurrent.futures
from dataclasses import asdict
import unittest
from world_rooms import RoomError, RoomRegistry


class RoomTests(unittest.TestCase):
    def setUp(self):
        self.now = 1000
        self.rooms = RoomRegistry(max_rooms=2, clock=lambda: self.now)
        self.mc = "1.21.11"

    def create(self, **kwargs):
        return self.rooms.create("Mundo del equipo", self.mc, **kwargs)

    def join(self, room):
        return self.rooms.join_by_code(room.code, self.mc)

    def test_private_code_and_public_discovery(self):
        private = self.create()
        public = self.create(public=True)
        self.assertEqual([r.room_id for r in self.rooms.public_rooms()], [public.info.room_id])
        self.assertNotIn("code", asdict(public.info))
        self.assertNotIn("host_secret", asdict(public.info))
        with self.assertRaises(RoomError):
            self.rooms.join_public(private.info.room_id, self.mc)
        self.assertEqual(self.join(private).room_id, private.info.room_id)
        self.assertEqual(self.rooms.join_public(public.info.room_id, self.mc).room_id, public.info.room_id)

    def test_ticket_single_use_and_room_binding(self):
        a, b = self.create(), self.create()
        ticket = self.join(a)
        with self.assertRaises(RoomError):
            self.rooms.redeem(b.info.room_id, ticket.ticket)
        member = self.rooms.redeem(a.info.room_id, ticket.ticket)
        self.assertTrue(self.rooms.is_active(a.info.room_id, member))
        with self.assertRaises(RoomError):
            self.rooms.redeem(a.info.room_id, ticket.ticket)

    def test_room_capacity_and_disconnect(self):
        room = self.create(guest_limit=1)
        ticket = self.join(room)
        with self.assertRaisesRegex(RoomError, "full"):
            self.join(room)
        member = self.rooms.redeem(room.info.room_id, ticket.ticket)
        with self.assertRaisesRegex(RoomError, "full"):
            self.join(room)
        self.assertTrue(self.rooms.disconnect(room.info.room_id, member))
        self.assertFalse(self.rooms.is_active(room.info.room_id, member))
        self.join(room)

    def test_ticket_expiry_frees_space(self):
        room = self.create(guest_limit=1)
        old = self.join(room)
        self.now += 60
        with self.assertRaises(RoomError):
            self.rooms.redeem(room.info.room_id, old.ticket)
        self.join(room)

    def test_room_expiry_revokes_active_members(self):
        room = self.create(ttl=60, public=True)
        ticket = self.join(room)
        member = self.rooms.redeem(room.info.room_id, ticket.ticket)
        self.now += 60
        self.assertFalse(self.rooms.is_active(room.info.room_id, member))
        self.assertEqual(self.rooms.public_rooms(), ())
        with self.assertRaises(RoomError):
            self.join(room)

    def test_close_requires_host_secret(self):
        room = self.create()
        ticket = self.join(room)
        with self.assertRaises(RoomError):
            self.rooms.close(room.info.room_id, room.code)
        self.rooms.close(room.info.room_id, room.host_secret)
        with self.assertRaises(RoomError):
            self.rooms.redeem(room.info.room_id, ticket.ticket)
        with self.assertRaises(RoomError):
            self.join(room)

    def test_rotate_revokes_code_and_pending(self):
        room = self.create()
        ticket = self.join(room)
        new_code = self.rooms.rotate_code(room.info.room_id, room.host_secret)
        self.assertNotEqual(new_code, room.code)
        with self.assertRaises(RoomError):
            self.join(room)
        with self.assertRaises(RoomError):
            self.rooms.redeem(room.info.room_id, ticket.ticket)
        self.rooms.join_by_code(new_code, self.mc)

    def test_version_and_modpack_must_match(self):
        room = self.create(modpack_sha256="a" * 64)
        for mc, digest in [("1.21.10", "a" * 64), (self.mc, None), (self.mc, "b" * 64)]:
            with self.assertRaisesRegex(RoomError, "incompatible"):
                self.rooms.join_by_code(room.code, mc, modpack_sha256=digest)
        self.rooms.join_by_code(room.code, self.mc, modpack_sha256="a" * 64)

    def test_global_limit_and_expiry(self):
        self.create(ttl=60)
        self.create()
        with self.assertRaisesRegex(RoomError, "limit"):
            self.create()
        self.now += 60
        self.create()

    def test_concurrent_guests_cannot_overbook(self):
        room = self.create(guest_limit=2)
        def join(_):
            try:
                self.join(room)
                return True
            except RoomError:
                return False
        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as executor:
            self.assertEqual(sum(executor.map(join, range(20))), 2)

    def test_invalid_limits_and_input(self):
        for kwargs in ({"guest_limit": True}, {"guest_limit": 0}, {"ttl": 59},
                       {"public": "yes"}, {"modpack_sha256": "invalid"}):
            with self.assertRaises(RoomError):
                self.create(**kwargs)
        with self.assertRaises(RoomError):
            self.rooms.create("Bad\nTitle", self.mc)
        with self.assertRaises(RoomError):
            self.rooms.join_by_code("invalid", self.mc)

    def test_ticket_clamped_to_room_lifetime_and_no_repr_secrets(self):
        room = self.create(ttl=60)
        self.now += 50
        ticket = self.join(room)
        self.assertEqual(ticket.expires_in_seconds, 10)
        self.assertNotIn(room.host_secret, repr(room))
        self.assertNotIn(room.code, repr(room))
        self.assertNotIn(ticket.ticket, repr(ticket))
