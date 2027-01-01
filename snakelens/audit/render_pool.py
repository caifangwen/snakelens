"""Reuse browser processes within one crawl, never page state across URLs."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack, suppress
from queue import LifoQueue
import os


class Renderer:
    def __init__(self):
        self.executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="render")
        self.resources = ExitStack()
        self.browser = None

    def reset(self):
        self.browser = None
        with suppress(Exception):
            self.resources.close()

    def launch(self):
        from playwright.sync_api import sync_playwright

        channel = os.getenv("SNAKELENS_BROWSER", "msedge")
        if channel not in ("msedge", "chrome"):
            raise ValueError("动态浏览器仅支持 msedge 或 chrome")
        session = self.resources.enter_context(sync_playwright())
        self.browser = session.chromium.launch(
            channel=channel, timeout=15000, headless=True,
            args=["--disable-background-networking", "--disable-quic",
                  "--force-webrtc-ip-handling-policy=disable_non_proxied_udp"],
        )
        self.resources.callback(self.browser.close)

    def render(self, callback, config):
        # Playwright's synchronous objects must stay on their owning thread.
        try:
            if self.browser is None or not self.browser.is_connected():
                self.reset()
                self.launch()
            context = self.browser.new_context(
                service_workers="block", user_agent=config["UA"],
                viewport={"width": 390 if config["移动"] else 1366, "height": 900},
            )
            try:
                return callback(context.new_page())
            finally:
                context.close()
        except Exception:
            self.reset()
            raise

    def close(self):
        with self.executor:
            if self.browser is not None:
                self.executor.submit(self.reset).result()


class RenderPool:
    def __init__(self):
        self.available = LifoQueue()
        self.workers = [Renderer(), Renderer()]
        for worker in self.workers:
            self.available.put(worker)

    def render(self, callback, config):
        worker = self.available.get()
        try:
            return worker.executor.submit(worker.render, callback, config).result()
        finally:
            self.available.put(worker)

    def close(self):
        for worker in self.workers:
            worker.close()
