"""Loopback HTTP contract; no real model calls or private data."""
import json
import sys
import threading
import unittest
from http.server import HTTPServer
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from serve_banik import Handler  # noqa: E402


class HttpTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = HTTPServer(("127.0.0.1",0), Handler)
        cls.server.planner = None
        cls.server.live_notices = False
        cls.url = f"http://127.0.0.1:{cls.server.server_port}"
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=3)

    def call(self, payload, headers=None):
        req = Request(self.url+"/api/banik", data=json.dumps(payload).encode(),
                      headers={"Content-Type":"application/json", **(headers or {})})
        with urlopen(req, timeout=5) as response:
            return json.load(response)

    def test_api_status(self):
        with urlopen(self.url+"/api/banik", timeout=5) as res:
            self.assertEqual(json.load(res), {"available":True,"model_available":False})
            self.assertEqual(res.headers["Cache-Control"],"no-store")

    def test_real_chat(self):
        r = self.call({"question":"Dokedy je otvorený Kaufland 24.12.2026?"})
        self.assertEqual(r["answer"]["details"]["places"][0]["hours"]["intervals"], [["07:00","11:00"]])

    def test_private_request_blocked(self):
        with self.assertRaises(HTTPError) as err:
            self.call({"question":"Faktúry","private_db":"/private.sqlite"})
        self.assertEqual(err.exception.code,400)

    def test_foreign_origin_and_host(self):
        for headers in ({"Origin":"https://example.org"},{"Host":"example.org"}):
            with self.subTest(headers=headers), self.assertRaises(HTTPError) as err:
                self.call({"question":"MHD"},headers)
            self.assertEqual(err.exception.code,403)

    def test_path_traversal(self):
        with self.assertRaises(HTTPError) as err:
            urlopen(self.url+"/../../handlova_egov_20261222.sqlite",timeout=5)
        self.assertEqual(err.exception.code,404)

    def test_body_limit(self):
        with self.assertRaises(HTTPError) as err:
            self.call({"question":"x"*9000})
        self.assertEqual(err.exception.code,413)


if __name__ == "__main__":
    unittest.main()
