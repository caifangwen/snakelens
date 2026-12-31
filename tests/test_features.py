import tempfile, threading, time, unittest
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest.mock import patch
from snakelens.storage.store import DB
from snakelens.audit.crawl import DEFAULT, run
from snakelens.integrations import model_manager as mm
from snakelens.ui.dashboard import charts


class Features(unittest.TestCase):
    def test_concurrency(self):
        lock = threading.Lock()
        barrier = threading.Barrier(2, timeout=4)
        calls = []

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                with lock:
                    calls.append(self.path)
                self.send_response(200)
                self.send_header("Content-Type", "text/html")
                self.end_headers()
                if self.path == "/robots.txt":
                    self.wfile.write(
                        b"User-agent: *\\nDisallow: /hidden".replace(b"\\n", b"\n")
                    )
                    return
                if self.path in ("/a", "/b"):
                    barrier.wait()
                self.wfile.write(b'<main>content <a href="/c">shared</a></main>')

        with tempfile.TemporaryDirectory() as home, ThreadingHTTPServer(
            ("127.0.0.1", 0), Handler
        ) as srv:
            threading.Thread(target=srv.serve_forever, daemon=True).start()
            db = DB(Path(home) / "test.db")
            base = f"http://127.0.0.1:{srv.server_port}"
            c = dict(DEFAULT, 间隔=0, 并发=2, 允许本机=True, 深度=1, 上限=2)
            run(
                db,
                [base + x for x in ["/a", "/b", "/a", "/hidden"]],
                c,
                lambda x: None,
                lambda: True,
            )
            self.assertEqual(len(db.latest()), 2)
            self.assertEqual(calls.count("/robots.txt"), 1)
            self.assertTrue(all(p.get("HTTP") == 200 for p in db.latest().values()))
            run(db, [], c, lambda x: None, lambda: True)
            srv.shutdown()
            self.assertEqual(calls.count("/c"), 1)
            self.assertNotIn("/hidden", calls)
            self.assertIn("禁止", db.latest()[base + "/hidden"]["错误"])

    def test_model_integrity(self):
        with tempfile.TemporaryDirectory() as home, patch.object(
            mm, "root", Path(home)
        ):
            dest = mm.folder("english")
            dest.mkdir(parents=True)
            for f in mm.LOCAL:
                (dest / f).write_bytes(b"bad")
            with self.assertRaises(mm.ModelError):
                mm.manage("select", "english", print, lambda: True)
            self.assertEqual(mm.active(), "off")
            with self.assertRaises(ValueError):
                mm.folder("../invalid")

    def test_provider_contracts(self):
        from snakelens.integrations.advice import PROVIDERS, endpoint, request_data, parse_response

        for provider in PROVIDERS:
            cfg = dict(
                DEFAULT, AI服务=provider, 模型="test", AI地址="https://example.org/api"
            )
            headers, body = request_data(cfg, "sys", "user", "test-secret")
            self.assertNotIn("test-secret", str(body))
            self.assertTrue(endpoint(cfg))
            if provider == "Ollama":
                self.assertEqual(headers, {})
                response = {
                    "message": {"content": "ok"},
                    "prompt_eval_count": 3,
                    "eval_count": 2,
                }
            elif provider == "Claude":
                self.assertIn("x-api-key", headers)
                response = {
                    "content": [{"type": "text", "text": "ok"}],
                    "usage": {"input_tokens": 3, "output_tokens": 2},
                }
            elif provider == "Gemini":
                self.assertIn("x-goog-api-key", headers)
                response = {
                    "candidates": [{"content": {"parts": [{"text": "ok"}]}}],
                    "usageMetadata": {"promptTokenCount": 3, "candidatesTokenCount": 2},
                }
            else:
                self.assertTrue(headers["Authorization"].startswith("Bearer "))
                response = {
                    "choices": [{"message": {"content": "ok"}}],
                    "usage": {"prompt_tokens": 3, "completion_tokens": 2},
                }
            self.assertEqual(parse_response(provider, response), ("ok", 3, 2))

    def test_advice_cache_and_consent(self):
        from snakelens.core import service
        import os
        from snakelens.audit.analysis import extract
        from snakelens.core.models import Input

        with tempfile.TemporaryDirectory() as home, patch.object(
            service, "root", Path(home)
        ), patch.dict(os.environ, SEO_AI_KEY="unit-test-secret"), patch(
            "snakelens.integrations.advice.requests.Session"
        ) as session:
            db = DB(service.path("default"))
            db.put(
                "配置",
                dict(DEFAULT, AI服务="Claude", 模型="test", 每百万Token价格=[2, 4]),
            )
            u = "https://example.com/product/item"
            html = "<main>Item</main>"
            db.save(
                u,
                html,
                "",
                dict(
                    URL=u,
                    最终地址=u,
                    HTTP=200,
                    XRobots="",
                    **extract(u, html, DEFAULT, {}),
                ),
            )
            res = service.execute("ai analyze", Input(url=u, allow_ai="OpenAI"))
            self.assertEqual(res.metadata["exit_code"], 10)
            session.assert_not_called()
            post = session.return_value.__enter__.return_value.post
            post.return_value.status_code = 200
            post.return_value.json.return_value = {
                "content": [{"type": "text", "text": "unit-test-secret: check title"}],
                "usage": {"input_tokens": 100, "output_tokens": 50},
            }
            q = Input(url=u, allow_ai="Claude")
            r = service.execute("ai analyze", q)
            self.assertEqual(r.data[0]["参考费用"], 0.0004)
            self.assertNotIn("unit-test-secret", r.model_dump_json())
            self.assertTrue(service.execute("ai analyze", q).data[0]["命中缓存"])
            self.assertEqual(post.call_count, 1)
            self.assertFalse(post.call_args.kwargs["allow_redirects"])

    def test_chart_empty_and_zero(self):
        self.assertEqual(charts({})["页面类型"][1], [])
        data = {
            "页面类型统计": [
                dict(类型="A", 页面数=1, 平均分=None),
                dict(类型="B", 页面数=2, 平均分=0),
            ]
        }
        self.assertEqual(charts(data)["各类型平均分"][1], [("B", 0)])
