import json, socket, ipaddress, time, hashlib, re, gzip
from urllib.parse import urlsplit, urljoin, urldefrag
from urllib.robotparser import RobotFileParser
import urllib3, certifi
from lxml import etree
from bs4 import UnicodeDammit
from snakelens.audit.analysis import BUSY_CONTENT, extract
from concurrent.futures import ThreadPoolExecutor
from threading import Lock
from snakelens.audit import network
from snakelens.audit.render_pool import RenderPool
from collections import defaultdict
from contextlib import nullcontext

DEFAULT = dict(
    站点="",
    单站=False,
    类型抓取={},
    关键词类型={},
    共享词组=[],
    行业词典={},
    纳入模板=[],
    网站类型="",
    语言="",
    地区="",
    模式="静态",
    等待CSS="",
    等待毫秒=900,
    增量=False,
    移动=False,
    深度=0,
    上限=100,
    间隔=1,
    并发=2,
    超时=18,
    重试=1,
    包含="",
    排除="",
    允许本机=False,
    UA="SnakeLens/1.0",
    必需={},
    语义阈值=0.72,
    主题阈值=0.35,
    分类={},
    区域={},
    权重={},
    阈值=88,
    GSC资源="",
    AI服务="兼容接口",
    AI温度=0.2,
    AI上限=1500,
    每日预算=0.0,
    项目预算=0.0,
    单次Token预算=0,
    页面模型={},
    AI超时=60,
    每百万Token价格=[],
    AI地址="",
    模型="",
    提示="根据证据列出原文、区域、建议、理由、优先级及置信度。",
)


def clean(url):
    u = urlsplit(urldefrag(url.strip())[0])
    if (
        u.scheme not in ("http", "https")
        or not u.hostname
        or u.username != None
        or "\\" in url
        or "%" in u.netloc
        or re.search(
            r"(?i)(?:^|&)(?:access_token|api_key|apikey|token|password|authorization|secret)=",
            u.query,
        )
    ):
        raise ValueError("非法 HTTP 地址")
    return u._replace(netloc=u.netloc.lower(), path=u.path or "/").geturl()


def sitemap_tree(b):
    if b.startswith(b"\x1f\x8b"):
        import io

        b = gzip.GzipFile(fileobj=io.BytesIO(b)).read(16000000)
    tree = etree.fromstring(
        b, etree.XMLParser(resolve_entities=False, no_network=True)
    )
    return tree


class Client:
    def __init__(self, c):
        from snakelens.audit.pacing import Budget
        self.budgets = defaultdict(lambda: Budget(c.get("并发", 1)))
        self.assets = {}
        self.asset_lock = Lock()
        self.c = c
        self.rules = {}
        self.last = defaultdict(float)
        self.cooldown = defaultdict(float)
        self.gates = defaultdict(Lock)
        self.policies = defaultdict(Lock)
        self.browsers = RenderPool()
        self.pools = {}
        self.addresses = {}
        self.pool_lock = Lock()

    def close(self):
        self.browsers.close()
        for pool in self.pools.values():
            pool.close()

    def pool_for(self, u, ip):
        # Retain the validated address and TLS hostname, even on shared CDNs.
        key = (u.scheme, u.netloc, ip)
        with self.pool_lock:
            if key in self.pools:
                return self.pools[key], True
            if u.scheme == "https":
                pool = urllib3.HTTPSConnectionPool(
                    ip, u.port or 443, server_hostname=u.hostname,
                    assert_hostname=u.hostname, ca_certs=certifi.where(), maxsize=8,
                )
            else:
                pool = urllib3.HTTPConnectionPool(ip, u.port or 80, maxsize=8)
            pool.ConnectionCls = network.HTTPS if u.scheme == "https" else network.HTTP
            if len(self.pools) >= 32:
                return pool, False
            self.pools[key] = pool
            return pool, True

    def ensure_policy(self, url):
        u = urlsplit(clean(url))
        origin = u.scheme + "://" + u.netloc
        with self.policies[origin]:
            if origin not in self.rules:
                status, h, b = self.request(origin + "/robots.txt", True)
                if status not in (200, 404, 410):
                    raise ValueError("robots.txt HTTP " + str(status))
                rp = RobotFileParser()
                rp.parse(
                    b.decode("utf8", "replace").splitlines() if status == 200 else []
                )
                self.rules[origin] = rp
            if not self.rules[origin].can_fetch(self.c["UA"], url):
                raise ValueError("robots.txt 禁止")

    def request(self, url, robots=False, conditional=None):
        c = self.c
        u = urlsplit(clean(url))
        host = u.hostname
        origin = u.scheme + "://" + u.netloc
        with self.pool_lock:
            expires, ip = self.addresses.get(origin, (0, None))
        if ip is None or expires <= time.monotonic():
            with network.timed("DNS毫秒"):
                port = u.port or (443 if u.scheme == "https" else 80)
                ips = [ipaddress.ip_address(a[4][0]) for a in
                       socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)]
            for addr in ips:
                if (not addr.is_global or addr.is_multicast) and not (
                    c["允许本机"] and addr.is_loopback
                ):
                    raise ValueError("地址受限")
            ip = str(next((i for i in ips if i.version == 4), ips[0]))
            with self.pool_lock:
                if len(self.addresses) < 32 or origin in self.addresses:
                    self.addresses[origin] = time.monotonic()+30, ip
        else:
            network.add("DNS复用")
        if not robots:
            self.ensure_policy(url)
        delay = c["间隔"]
        if not robots:
            policy = self.rules[origin]
            rate = policy.request_rate(c["UA"])
            delay = max(
                delay,
                policy.crawl_delay(c["UA"]) or 0,
                rate.seconds / rate.requests if rate and rate.requests else 0,
            )
        if delay > 120:
            raise ValueError("站点规定的抓取间隔超过 120 秒，已跳过")
        queued = time.perf_counter()
        with self.budgets[origin].slot() as status:
            network.add("并发排队毫秒", (time.perf_counter()-queued)*1000)
            paced = time.perf_counter()
            while True:
                with self.gates[origin]:
                    now = time.monotonic()
                    ready = max(self.last[origin] + delay, self.cooldown[origin])
                    if ready <= now:
                        self.last[origin] = now
                        break
                    if ready - now > 120:
                        from snakelens.audit.pacing import OriginPaused
                        raise OriginPaused("站点限流，请稍后重试")
                # Let in-flight responses publish Retry-After before we wake.
                time.sleep(ready - now)
            network.add("限速等待毫秒", (time.perf_counter()-paced)*1000)
            network.add("请求次数")
            pool, shared = self.pool_for(u, ip)
            with nullcontext() if shared else pool:
                started = time.monotonic()
                status[0] = (408, c["超时"])
                r = pool.urlopen(
                    "GET",
                    u._replace(scheme="", netloc="").geturl(),
                    headers={
                        **(conditional or {}),
                        "Host": u.netloc.encode("idna").decode(),
                        "User-Agent": c["UA"],
                    },
                    redirect=False,
                    retries=False,
                    timeout=c["超时"],
                    preload_content=False,
                )
                try:
                    with network.timed("读取毫秒"):
                        b = r.read(8000001)
                    from snakelens.core.resources import downloaded
                    downloaded(len(b))
                    if len(b) > 8000000:
                        raise ValueError("响应超过 8 MB")
                    status[0] = (r.status, time.monotonic()-started)
                    if r.status in (429, 503):
                        retry = r.headers.get("Retry-After")
                        try:
                            seconds = urllib3.util.Retry().parse_retry_after(retry) if retry else 0
                        except (ValueError, OverflowError, urllib3.exceptions.InvalidHeader):
                            seconds = 0
                        with self.gates[origin]:
                            self.cooldown[origin] = max(
                                self.cooldown[origin], time.monotonic() + max(1, seconds)
                            )
                    return r.status, r.headers, b
                finally:
                    r.close()
                    r.release_conn()

    def fetch(self, url, conditional=None):
        for step in range(8):
            if self.c.get("单站"):
                from snakelens.storage.sites import check

                check(self.c["站点"], [url])
            for n in range(self.c["重试"] + 1):
                try:
                    s, h, b = self.request(
                        url, conditional=conditional if step == 0 else None
                    )
                    if n == self.c["重试"] or (s < 500 and s not in (408, 429)):
                        break
                except (OSError, urllib3.exceptions.HTTPError):
                    origin = urlsplit(url)
                    with self.pool_lock:
                        self.addresses.pop(origin.scheme + "://" + origin.netloc, None)
                    if n == self.c["重试"]:
                        raise
                time.sleep(min(4, 0.5 * 2 ** min(n, 3)))
            if s not in (301, 302, 303, 307, 308):
                return url, s, h, b
            url = clean(urljoin(url, h["Location"]))
        raise ValueError("重定向过多")

    def sitemap(self, url, seen):
        if url in seen or len(seen) >= 100:
            return
        seen.add(url)
        final, s, h, b = self.fetch(url)
        if s != 200:
            raise ValueError("Sitemap HTTP " + str(s))
        tree = sitemap_tree(b)
        for loc in tree.xpath('/*/*/*[local-name()="loc"]/text()'):
            if tree.tag.endswith("sitemapindex"):
                yield from self.sitemap(clean(loc), seen)
            else:
                yield clean(loc)

    def asset(self, url, kind):
        if kind not in ("stylesheet", "script") or urlsplit(url).query:
            return self.request(url)
        with self.asset_lock:
            cached = self.assets.get(url)
            if cached and cached[0] > time.monotonic():
                return cached[1]
        started = time.monotonic()
        result = self.request(url)
        code, headers, body = result
        flags = {v.strip().lower() for v in headers.get("Cache-Control", "").split(",")}
        ttl = next((int(v[8:]) for v in flags if re.fullmatch(r"max-age=[0-9]{1,9}", v)), 0)
        age = headers.get("Age", "0")
        if (code == 200 and len(body) <= 512000 and {"public","immutable"} <= flags
                and not {"private","no-store","no-cache"} & {v.split("=")[0] for v in flags}
                and "Set-Cookie" not in headers and "Vary" not in headers
                and re.fullmatch("[0-9]{1,9}", age) and ttl > int(age)):
            with self.asset_lock:
                if len(self.assets) < 64:
                    self.assets[url] = (started + min(300, ttl-int(age)), result)
        return result

    def render(self, url, html, selector=""):
        c = self.c

        def capture(page):
            deadline = time.monotonic() + c["超时"]
            def route(r):
                q = r.request
                try:
                    if (
                        q.method != "GET"
                        or urlsplit(q.url).netloc != urlsplit(url).netloc
                    ):
                        return r.abort()
                    if q.is_navigation_request():
                        if clean(q.url) == url:
                            return r.fulfill(
                                body=html, content_type="text/html; charset=utf-8"
                            )
                        return r.abort()
                    if time.monotonic() >= deadline:
                        return r.abort()
                    if q.resource_type not in ("script", "xhr", "fetch", "stylesheet"):
                        return r.abort()
                    s, h, b = self.asset(q.url, q.resource_type)
                    return r.fulfill(
                        status=s,
                        body=b,
                        content_type=h.get("content-type", "text/plain"),
                    )
                except Exception:
                    r.abort()

            page.route("**/*", route)
            page.route_web_socket("**/*", lambda ws: ws.close())
            page.set_default_timeout(c["超时"] * 1000)
            page.goto(url, wait_until="domcontentloaded")
            if c["等待CSS"] and selector == c["等待CSS"]:
                page.wait_for_selector(selector)
            elif selector:
                from playwright.sync_api import TimeoutError as RenderTimeout

                try:
                    if selector in ("article p,.entry-content p", ".sku,.summary,.specs,[itemprop=price],.post_content p,.product-description") or "product-short-description" in selector or "#tab-description" in selector:
                        page.locator(selector).filter(has_text=re.compile(r"\S")).first.wait_for(state="attached", timeout=2500)
                    else:
                        page.wait_for_selector(selector, state="attached", timeout=2500)
                except RenderTimeout:
                    pass
            page.wait_for_timeout(c["等待毫秒"])
            # A matching heading or container may still be a loading shell.
            remaining = min(2500, int((deadline - time.monotonic()) * 1000))
            if remaining > 0 and page.locator(BUSY_CONTENT).count():
                from playwright.sync_api import TimeoutError as RenderTimeout
                try:
                    page.locator(BUSY_CONTENT).first.wait_for(state="detached", timeout=remaining)
                except RenderTimeout:
                    pass  # Extraction records unresolved busy regions for review.
            return page.content()

        return self.browsers.render(capture, c)


def extraction_key(config,manual):
    payload = ["dom-5",config["分类"],config["区域"],manual]
    return hashlib.sha256(json.dumps(payload,ensure_ascii=False).encode()).hexdigest()


def usable_static(page):
    areas = page["区域"]
    return bool(areas.get("H1") and len(areas.get("正文", "")) >= 100 and
                any(areas.get(k) for k in ("短描述", "长描述", "分类介绍", "卡片", "导言", "规格")))


def run(db, urls, c, log, control, sitemap=False, progress=None):
    client = Client(c)
    try:
        return _run(client, db, urls, c, log, control, sitemap, progress)
    finally:
        client.close()


def _run(client, db, urls, c, log, control, sitemap, progress):
    width = c.get("并发", 1)
    if type(width) is not int or not 1 <= width <= 8:
        raise ValueError("并发数必须为 1 至 8 的整数")
    home = []
    if sitemap:
        urls = list(client.sitemap(clean(urls[0]), set()))
        if not urls:
            raise ValueError("站点地图没有可抓取的网址")
    if urls:
        seeds = list(dict.fromkeys(clean(x) for x in urls))
        if c.get("单站"):
            from snakelens.storage.sites import check
            check(c["站点"], seeds)
        if (c.get("发现站点地图") and not sitemap and len(seeds) == 1
                and urlsplit(seeds[0]).path == "/" and not urlsplit(seeds[0]).query
                and c["上限"] > 1 and c["深度"] > 0):
            home = seeds
        db.reset_queue(seeds, dict(home=home, depth=c["深度"]))
    else:
        stored = db.sql("select value from settings where key='crawl_context'")
        if stored:
            context = json.loads(stored[0][0])
            home = context.get("home", [])
            c = dict(c, 深度=c["深度"] or context.get("depth", 0), 发现站点地图=bool(home))
    import asyncio
    from snakelens.audit.pipeline import process

    task = process(client, db, c, width, log, control, progress, home)
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(task)
    with ThreadPoolExecutor(1) as worker:
        return worker.submit(asyncio.run, task).result()


def download(client, db, c, url, data):
    raw = ""
    previous = None
    headers = {}
    if c.get("增量") and c["模式"] != "动态":
        old = db.sql(
            "select raw,data from snapshots where url=? order by id desc limit 1",
            url,
        )
        if old:
            previous = json.loads(old[0][1])
            if (
                previous.get("HTTP") == 200
                and previous["最终地址"] == url
                and not previous.get("错误")
                and not previous.get("渲染")
                and previous.get("UA") == c["UA"]
            ):
                headers = {
                    k: previous[src]
                    for k, src in [
                        ("If-None-Match", "ETag"),
                        ("If-Modified-Since", "LastModified"),
                    ]
                    if previous.get(src)
                }
    t = time.monotonic()
    token = network.current.set(data)
    try:
        final, s, h, b = client.fetch(url, headers)
    finally:
        network.current.reset(token)
    data.update(响应状态=s, UA=c["UA"])
    if s == 304 and headers and final == url:
        raw = old[0][0]
        s = 200
        data.update(
            复用原文=True,
            ETag=previous.get("ETag"),
            LastModified=previous.get("LastModified"),
            XRobots=previous.get("XRobots", ""),
        )
    data.update(
        ETag=h.get("ETag", data.get("ETag")),
        LastModified=h.get("Last-Modified", data.get("LastModified")),
    )
    data.update(
        最终地址=final,
        HTTP=s,
        毫秒=round((time.monotonic() - t) * 1000),
        字节=len(b),
        XRobots=h.get("X-Robots-Tag", data.get("XRobots", "")),
    )
    if s != 200 or "html" not in h.get("Content-Type", "html").lower():
        raise ValueError("非 HTML 或 HTTP " + str(s))
    raw = raw or UnicodeDammit(b, is_html=True).unicode_markup
    return raw, previous


def prepare(final, raw, c, manual):
    data = {}
    from snakelens.audit.profiles import wait_for
    from bs4 import BeautifulSoup

    initial = extract(final, raw, c, manual)
    kind = initial["类型"]
    rule = c.get("类型抓取", {}).get(kind, {})
    mode = rule.get("模式") or c["模式"]
    selector = rule.get("等待CSS") or c["等待CSS"] or wait_for(kind)
    data["抓取策略"] = kind + " · " + mode + " · " + selector
    # A price or SKU alone can satisfy the default wait selector while
    # description panels or cards are still pending hydration.
    wait_content = False
    static_ready = False
    if mode == "自动" and not (rule.get("等待CSS") or c["等待CSS"]):
        if initial["正文加载中"]:
            return initial, mode, "main,article,[role=main],#main,.entry-content", True, data["抓取策略"] + " · 正文加载中"
        from snakelens.audit.analysis import AREAS
        important = {"产品": ("短描述", "长描述"), "产品分类": ("卡片",),
                     "产品列表": ("卡片",), "博客": ("导言",)}.get(kind, ())
        pending = [z for z in important if not initial["区域"].get(z)]
        # Generic theme fetch() calls alone do not imply missing product copy.
        explicit_loader = re.search(r"(?i)data-(?:ajax|load-url)|aria-busy=.true|innerHTML\s*=",raw)
        static_ready = usable_static(initial) and (
            (kind == "博客" and bool(initial["区域"].get("导言")))
            or (kind == "产品" and bool(initial["区域"].get("规格"))
                and any(initial["区域"].get(z) for z in important))
        )
        # A missing H1 is an audit finding, not a reason to discard
        # an already populated server-rendered article.
        if (kind == "博客" and not explicit_loader and initial["区域"].get("Title")
                and sum(block["元素"] == "p" and len(block["原文"]) >= 60
                        for block in initial["段落"]) >= 3):
            static_ready = True
        if (kind in ("关于", "联系", "服务") and not explicit_loader
                and initial["区域"].get("H1") and len(initial["区域"].get("正文", "")) >= 500):
            static_ready = True
        if pending and (not static_ready or explicit_loader) and re.search(
            r"(?i)data-(?:lazy|ajax|load-url)|aria-busy=.true|__NEXT_DATA__|innerHTML\s*=|fetch\s*\(", raw
        ):
            wait_content = True
            selector = wait_for(kind) if kind == "博客" else ",".join(AREAS[z] for z in pending)
            data["抓取策略"] += " · 等待动态内容"
    if (
        mode == "动态"
        or mode == "自动"
        and (
            wait_content or (not static_ready and not BeautifulSoup(raw, "lxml").select_one(selector))
            or len(
                re.sub(
                    "<[^>]+>", "", re.sub("(?is)<script.*?</script>", "", raw)
                ).strip()
            )
            < 100
        )
    ):
        return initial, mode, selector, True, data["抓取策略"]
    return initial, mode, selector, False, data["抓取策略"]
