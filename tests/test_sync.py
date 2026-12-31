import unittest, tempfile
from pathlib import Path
from snakelens.storage.store import DB
from snakelens.sync.engine import sync, state, history
from snakelens.sync.store import Folder


class Replication(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.a = DB(self.root / "a.db")
        self.b = DB(self.root / "b.db")
        self.store = Folder(self.root)
        self.url = "https://example.org/"
        self.a.put("配置", {"AI地址": "secret", "站点": self.url})
        self.a.put("关键词映射", [dict(URL=self.url, 关键词="pump")])

    def test_roundtrip(self):
        info = sync(self.a, self.store)
        self.assertEqual(sync(self.a, self.store), info)
        sync(self.b, self.store, project=info["project"])
        self.assertNotIn("AI地址", self.b.get("配置"))
        self.assertEqual(self.a.get("关键词映射"), self.b.get("关键词映射"))
        self.b.put("关键词映射", [])
        sync(self.b, self.store)
        sync(self.a, self.store)
        self.assertEqual(self.a.get("关键词映射"), [])
        self.assertEqual(len(history(self.store, info["project"])), 2)

    def test_corruption(self):
        info = sync(self.a, self.store)
        for name in self.store.names():
            if name.endswith(".obj"):
                self.store.put(name, b"broken")
        with self.assertRaises(ValueError):
            sync(self.b, self.store, project=info["project"])
        self.assertEqual(state(self.b), {})

    def test_s3(self):
        from snakelens.sync.s3 import Bucket
        from botocore.stub import Stubber
        import io

        bucket = Bucket("https://example.org", "test", "auto", "test", "test")
        key = "a" * 32 + "-" + "b" * 64 + ".obj"
        args = dict(Bucket="test", Key="SnakeLensSync/" + key)
        with Stubber(bucket.client) as stub:
            stub.add_response("put_object", {}, dict(args, Body=b"test"))
            stub.add_response("list_objects_v2", dict(Contents=[{"Key": args["Key"]}]))
            stub.add_response("get_object", dict(Body=io.BytesIO(b"test")), args)
            bucket.put(key, b"test")
            self.assertEqual(bucket.names(), {key})
            self.assertEqual(bucket.get(key), b"test")
            stub.assert_no_pending_responses()

    def test_dav(self):
        from http.server import BaseHTTPRequestHandler, HTTPServer
        from threading import Thread
        from snakelens.sync.webdav import WebDAV

        objects = {}

        class Handler(BaseHTTPRequestHandler):
            def answer(self, data):
                self.send_response(200)
                self.end_headers()
                self.wfile.write(data)

            def do_PUT(self):
                objects[self.path] = self.rfile.read(
                    int(self.headers["Content-Length"])
                )
                self.answer(b"")

            def do_GET(self):
                self.answer(objects[self.path])

            def do_PROPFIND(self):
                entries = "".join(f"<href>{k}</href>" for k in objects)
                self.answer(
                    ('<multistatus xmlns="DAV:">' + entries + "</multistatus>").encode()
                )

        with HTTPServer(("127.0.0.1", 0), Handler) as srv:
            Thread(target=srv.serve_forever, daemon=True).start()
            try:
                remote = WebDAV(
                    f"http://127.0.0.1:{srv.server_port}/folder", "test", "temporary"
                )
                info = sync(self.a, remote)
                sync(self.b, remote, project=info["project"])
                self.assertEqual(self.a.get("关键词映射"), self.b.get("关键词映射"))
            finally:
                srv.shutdown()
        with self.assertRaises(ValueError):
            WebDAV("http://example.org/", "user", "test")

    def test_merge_and_conflict(self):
        first = sync(self.a, self.store)
        sync(self.b, self.store, project=first["project"])
        for db, key in ((self.a, "motor"), (self.b, "battery")):
            db.put(
                "关键词映射", db.get("关键词映射") + [dict(URL=self.url, 关键词=key)]
            )
            sync(db, self.store)
        sync(self.a, self.store)
        self.assertEqual(len(self.a.get("关键词映射")), 3)
        self.a.put("关键词映射", [])
        sync(self.a, self.store)
        self.b.put("关键词映射", [dict(URL=self.url, 关键词="pump", 类别="核心")])
        before = state(self.b)
        with self.assertRaisesRegex(ValueError, "冲突"):
            sync(self.b, self.store)
        self.assertEqual(state(self.b), before)
        sync(self.b, self.store, choice="local")
        self.assertEqual(self.b.get("关键词映射")[0]["类别"], "核心")

    def test_sealed(self):
        from snakelens.sync.sealed import Sealed

        secure = Sealed(self.store, "test-only-phrase")
        info = sync(self.a, secure)
        self.assertTrue(
            all(self.store.get(n).startswith(b"SL1") for n in self.store.names())
        )
        with self.assertRaisesRegex(ValueError, "口令"):
            sync(
                self.b,
                Sealed(self.store, "another-passphrase"),
                project=info["project"],
            )
        self.assertFalse(state(self.b))
        sync(self.b, secure, project=info["project"])
        self.assertEqual(self.a.get("关键词映射"), self.b.get("关键词映射"))

    def test_restore_versions(self):
        for day in ("01", "02", "03"):
            self.a.save(self.url, day, "", dict(URL=self.url))
            self.a.sql(
                "update snapshots set stamp=? where id=?", f"2026-01-{day}", int(day)
            )
        x = sync(self.a, self.store, "完整")
        sync(self.b, self.store, "完整", x["project"])
        self.assertEqual(
            self.b.sql("select raw from snapshots order by id"),
            [("01",), ("02",), ("03",)],
        )
        self.assertEqual(sync(self.b, self.store, "完整"), x)

    def test_full(self):
        self.a.save(self.url, "abc" * 400, "", dict(URL=self.url))
        x = sync(self.a, self.store, "完整")
        sync(self.b, self.store, "完整", x["project"])
        self.assertEqual(self.b.sql("select raw from snapshots"), [("abc" * 400,)])
