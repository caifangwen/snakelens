import json, socket, ipaddress, time, hashlib, re, gzip
from urllib.parse import urlsplit, urljoin, urldefrag
from urllib.robotparser import RobotFileParser
import urllib3, certifi
from lxml import etree
from bs4 import UnicodeDammit
from snakelens.audit.analysis import extract
from concurrent.futures import ThreadPoolExecutor, wait, FIRST_COMPLETED
from threading import Lock, BoundedSemaphore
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


class Client:
    def __init__(self, c):
        self.c = c
        self.rules = {}
        self.last = defaultdict(float)
        self.gates = defaultdict(Lock)
        self.policies = defaultdict(Lock)
        self.browsers = BoundedSemaphore(2)

    def request(self, url, robots=False, conditional=None):
        c = self.c
        u = urlsplit(clean(url))
        host = u.hostname
        origin = u.scheme + "://" + u.netloc
        ips = [
            ipaddress.ip_address(a[4][0])
            for a in socket.getaddrinfo(host, u.port or 80, type=socket.SOCK_STREAM)
        ]
        for ip in ips:
            if (not ip.is_global or ip.is_multicast) and not (
                c["允许本机"] and ip.is_loopback
            ):
                raise ValueError("地址受限")
        with self.policies[origin] if not robots else nullcontext():
            if not robots and origin not in self.rules:
                status, h, b = self.request(origin + "/robots.txt", True)
                if status not in (200, 404, 410):
                    raise ValueError("robots.txt HTTP " + str(status))
                rp = RobotFileParser()
                rp.parse(
                    b.decode("utf8", "replace").splitlines() if status == 200 else []
                )
                self.rules[origin] = rp
            if not robots and not self.rules[origin].can_fetch(c["UA"], url):
                raise ValueError("robots.txt 禁止")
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
        with self.gates[origin]:
            time.sleep(max(0, self.last[origin] + delay - time.monotonic()))
            self.last[origin] = time.monotonic()
        ip = str(next((i for i in ips if i.version == 4), ips[0]))
        pool = (
            urllib3.HTTPSConnectionPool(
                ip,
                u.port or 443,
                server_hostname=host,
                assert_hostname=host,
                ca_certs=certifi.where(),
            )
            if u.scheme == "https"
            else urllib3.HTTPConnectionPool(ip, u.port or 80)
        )
        with pool:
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
                b = r.read(8000001)
                from snakelens.core.resources import downloaded
                downloaded(len(b))
                if len(b) > 8000000:
                    raise ValueError("响应超过 8 MB")
                return r.status, r.headers, b
            finally:
                r.close()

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
                    if s < 500 or n == self.c["重试"]:
                        break
                except (OSError, urllib3.exceptions.HTTPError):
                    if n == self.c["重试"]:
                        raise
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
        if b.startswith(b"\x1f\x8b"):
            import io

            b = gzip.GzipFile(fileobj=io.BytesIO(b)).read(16000000)
        tree = etree.fromstring(
            b, etree.XMLParser(resolve_entities=False, no_network=True)
        )
        for loc in tree.xpath('/*/*/*[local-name()="loc"]/text()'):
            if tree.tag.endswith("sitemapindex"):
                yield from self.sitemap(clean(loc), seen)
            else:
                yield clean(loc)

    def render(self, url, html, selector=""):
        from playwright.sync_api import sync_playwright

        c = self.c
        import os
        channel = os.getenv("SNAKELENS_BROWSER", "msedge")
        if channel not in ("msedge", "chrome"):
            raise ValueError("动态浏览器仅支持 msedge 或 chrome")
        with sync_playwright() as p:
            browser = p.chromium.launch(
                channel=channel, timeout=15000,
                headless=True,
                args=[
                    "--disable-background-networking",
                    "--disable-quic",
                    "--force-webrtc-ip-handling-policy=disable_non_proxied_udp",
                ],
            )
            page = browser.new_page(
                service_workers="block",
                user_agent=c["UA"],
                viewport={"width": 390 if c["移动"] else 1366, "height": 900},
            )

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
                    s, h, b = self.request(q.url)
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
            return page.content()


def extraction_key(config,manual):
    payload = ["dom-1",config["分类"],config["区域"],manual]
    return hashlib.sha256(json.dumps(payload,ensure_ascii=False).encode()).hexdigest()


def usable_static(page):
    areas = page["区域"]
    return bool(areas.get("H1") and len(areas.get("正文", "")) >= 100 and
                any(areas.get(k) for k in ("短描述", "长描述", "分类介绍", "卡片", "导言", "规格")))


def run(db, urls, c, log, control, sitemap=False, progress=None):
    client = Client(c)
    if sitemap:
        urls = list(client.sitemap(clean(urls[0]), set()))
    if urls:
        seeds = list(dict.fromkeys(clean(x) for x in urls))
        if c.get("单站"):
            from snakelens.storage.sites import check

            check(c["站点"], seeds)
        db.reset_queue(seeds)
    width = c.get("并发", 1)
    if type(width) is not int or not 1 <= width <= 8:
        raise ValueError("并发数必须为 1 至 8 的整数")

    phases = {}
    phase_lock = Lock()

    def phase(url, name):
        with phase_lock:
            phases[url] = name

    def fetch_one(row):
        url, d = row
        raw = dom = ""
        children = []
        data = dict(URL=url)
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
        try:
            t = time.monotonic()
            phase(url, "下载")
            final, s, h, b = client.fetch(url, headers)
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
            from snakelens.audit.profiles import wait_for
            from bs4 import BeautifulSoup

            manual = db.get("人工", {}).get(url, {})
            phase(url, "解析")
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
                try:
                    phase(url, "等待浏览器")
                    with client.browsers:
                        phase(url, "动态渲染")
                        dom = client.render(final, raw, selector)
                except Exception as exc:
                    if mode != "自动" or type(exc).__name__ != "TimeoutError" or not usable_static(initial):
                        raise
                    data["静态回退"] = str(exc)[:180]
                    data["抓取策略"] += " · 动态超时，使用静态内容"
            phase(url, "解析")
            data["渲染"] = bool(dom)
            data.update(extract(final, dom, c, manual) if dom else initial)
            data["提取签名"] = extraction_key(c,manual)
            data["哈希"] = hashlib.sha256((dom or raw).encode()).hexdigest()
            if previous and previous.get("哈希"):
                data["内容变化"] = data["哈希"] != previous["哈希"]
            if d < rule.get("深度", c["深度"]):
                for link in data["链接"]:
                    x = link["目标"]
                    if (
                        link["内部"]
                        and re.search(c["包含"], x)
                        and not (c["排除"] and re.search(c["排除"], x))
                    ):
                        children.append((x, d + 1))
        except Exception as exc:
            data["错误"] = str(exc)[:400]
        return url, raw, dom, data, children if "错误" not in data else []

    from collections import Counter
    from snakelens.core.resources import completed as count_page

    completed = 0
    active = {}
    pending = 0
    errors = 0
    previous = None
    stopping = False

    def notify():
        nonlocal previous
        if progress:
            with phase_lock:
                states = dict(Counter(phases.values()))
            value = dict(stage="抓取", processed=completed, pending=pending,
                         errors=errors, active=states)
            if value != previous:
                progress(value)
                previous = value

    with ThreadPoolExecutor(max_workers=width, thread_name_prefix="crawler") as pool:
        while completed < c["上限"]:
            stopping = stopping or not control()
            slots = min(width, c["上限"]-completed) - len(active)
            if slots and not stopping:
                counts = dict(db.sql("select state,count(*) from queue group by state"))
                pending = min(counts.get("等待",0), c["上限"]-completed)
                errors = counts.get("失败",0)
                # Active URLs stay resumable in SQLite until their snapshots commit.
                rows = db.sql("select url,depth from queue where state='等待' order by rowid limit ?",width)
                running = set(active.values())
                for row in rows:
                    url = row[0]
                    if url in running:
                        continue
                    if not slots:
                        break
                    phase(url, "准备")
                    log(f"开始 {url}")
                    active[pool.submit(fetch_one,row)] = url
                    slots -= 1
            notify()
            if not active:
                break
            done,_ = wait(active,timeout=0.3,return_when=FIRST_COMPLETED)
            for future in done:
                url = active.pop(future)
                item = future.result()
                if "错误" in item[3]:
                    log(item[3]["错误"])
                    errors += 1
                db.commit_page(*item)
                with phase_lock:
                    phases.pop(url,None)
                count_page()
                completed += 1
                pending = max(0,pending-1)
                if item[4]:
                    pending = min(c["上限"]-completed,db.sql("select count(*) from queue where state='等待'")[0][0])
                log(f"完成 {completed} · {url}" if "错误" not in item[3] else f"失败 · {url}")
                notify()
