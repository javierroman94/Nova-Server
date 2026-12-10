import unittest
from unittest.mock import MagicMock
from horizon_api import HorizonAPI, NoRedirect

class HorizonAPITests(unittest.TestCase):
    def test_reject_remote(self):
        for url in ("http://example.com:8080","http://localhost:8080","http://127.0.0.1:8080/path"):
            with self.assertRaises(ValueError):
                HorizonAPI(url,"secret")
    def test_reject_route(self):
        with self.assertRaises(ValueError):
            HorizonAPI("http://127.0.0.1:8080","secret").request("POST","command")
    def test_request(self):
        api=HorizonAPI("http://127.0.0.1:8080","secret")
        api.opener=MagicMock()
        api.opener.open.return_value.__enter__.return_value.read.return_value=b'{"running":true}'
        self.assertEqual(api.request("GET","status"),{"running":True})
        req=api.opener.open.call_args.args[0]
        self.assertEqual(req.full_url,"http://127.0.0.1:8080/api/v1/status")
        self.assertEqual(req.get_header("Authorization"),"Bearer secret")
    def test_redirect(self):
        with self.assertRaises(ValueError):
            NoRedirect().redirect_request()
