"""An existing WebDAV collection. Never follow redirects with credentials."""

from urllib.parse import urlsplit, unquote
from xml.etree import ElementTree
import requests
from .store import NAME, safe


class WebDAV:
    def __init__(self, url, user, password):
        parts = urlsplit(url)
        if (
            not parts.hostname
            or parts.username is not None
            or parts.query
            or parts.fragment
            or (
                parts.scheme != "https"
                and not (
                    parts.scheme == "http"
                    and parts.hostname in ("localhost", "127.0.0.1", "::1")
                )
            )
        ):
            raise ValueError("请填写 HTTPS 目录地址，账号与密码单独输入")
        self.url = url.rstrip("/") + "/"
        self.session = requests.Session()
        self.session.trust_env = False
        if user:
            self.session.auth = (user, password)

    def request(self, method, name="", data=None):
        headers = (
            {"Depth": "1", "Content-Type": "application/xml"}
            if method == "PROPFIND"
            else {}
        )
        response = self.session.request(
            method,
            self.url + (safe(name) if name else ""),
            data=data,
            headers=headers,
            timeout=(10, 90),
            allow_redirects=False,
        )
        if not 200 <= response.status_code < 300:
            raise ValueError(f"WebDAV {method} 返回 HTTP {response.status_code}")
        return response.content

    def names(self):
        data = self.request(
            "PROPFIND",
            data=b'<propfind xmlns="DAV:"><prop><resourcetype/></prop></propfind>',
        )
        tree = ElementTree.fromstring(data)
        return {
            name
            for item in tree.iter("{DAV:}href")
            if NAME.fullmatch(
                name := unquote(urlsplit(item.text or "").path.split("/")[-1])
            )
        }

    def get(self, name):
        return self.request("GET", name)

    def put(self, name, data):
        self.request("PUT", name, data)
