"""Opt-in, read-only Search Console client. No credentials in project files."""

from datetime import date
from urllib.parse import quote, urlsplit
import hashlib, json, re
import requests
from snakelens.storage.store import root, Path, now
from snakelens.audit.crawl import clean

SCOPE = "https://www.googleapis.com/auth/webmasters.readonly"
TOKEN = "https://oauth2.googleapis.com/token"
INSPECT = "https://searchconsole.googleapis.com/v1/urlInspection/index:inspect"
DIMENSIONS = ["date", "page", "query", "country", "device"]


class AuthorizationError(Exception):
    pass


class SourceError(Exception):
    pass


def credential_name(project):
    return (
        "WebsiteSEOAuditor/GSC/"
        + hashlib.sha256(
            str((root / project).resolve()).casefold().encode()
        ).hexdigest()
    )


def authorize(project, client_file):
    import win32cred
    from google_auth_oauthlib.flow import InstalledAppFlow
    import logging

    logging.getLogger("google_auth_oauthlib.flow").setLevel(logging.WARNING)
    try:
        source = json.loads(Path(client_file).read_text("utf-8-sig"))["installed"]
        config = {
            "client_id": source["client_id"],
            "client_secret": source["client_secret"],
            "auth_uri": "https://accounts.google.com/o/oauth2/auth",
            "token_uri": TOKEN,
            "redirect_uris": ["http://localhost"],
        }
        if not config["client_id"].endswith(".apps.googleusercontent.com"):
            raise ValueError()
        flow = InstalledAppFlow.from_client_config(
            {"installed": config}, scopes=[SCOPE], autogenerate_code_verifier=True
        )
        credentials = flow.run_local_server(
            host="127.0.0.1",
            port=0,
            timeout_seconds=180,
            authorization_prompt_message=None,
            success_message="Authorization received. Return to SnakeLens.",
            prompt="consent",
            access_type="offline",
        )
        if not credentials.refresh_token:
            raise ValueError()
        secret = json.dumps(
            [config["client_id"], config["client_secret"], credentials.refresh_token]
        ).encode("utf8")
        win32cred.CredWrite(
            dict(
                Type=win32cred.CRED_TYPE_GENERIC,
                TargetName=credential_name(project),
                CredentialBlob=secret,
                Persist=win32cred.CRED_PERSIST_LOCAL_MACHINE,
                UserName="GSC",
            ),
            0,
        )
    except Exception:
        raise AuthorizationError(
            "授权未完成。请检查桌面 OAuth 客户端文件、浏览器授权及 Windows 凭据管理器。"
        ) from None


def post(url, payload, token=None):
    try:
        if token:
            response = requests.post(
                url,
                json=payload,
                headers={"Authorization": "Bearer " + token},
                allow_redirects=False,
                timeout=35,
            )
        else:
            response = requests.post(
                TOKEN, data=payload, allow_redirects=False, timeout=25
            )
        if (
            response.status_code in (401, 403)
            or not token
            and response.status_code == 400
        ):
            raise AuthorizationError(
                "Google 授权或资源访问失败，请检查权限、API 配额及授权状态"
            )
        if response.status_code != 200:
            raise SourceError("Google HTTP " + str(response.status_code))
        result = response.json()
        if not isinstance(result, dict):
            raise SourceError("Google 返回格式无效")
        return result
    except (requests.RequestException, ValueError):
        raise SourceError("Google 连接超时或返回格式无效") from None


def access_token(project):
    import win32cred

    try:
        client, secret, refresh = json.loads(
            win32cred.CredRead(
                credential_name(project), win32cred.CRED_TYPE_GENERIC, 0
            )["CredentialBlob"]
        )
    except Exception:
        raise AuthorizationError("请先在桌面端为当前项目授权 Search Console") from None
    token = post(
        TOKEN,
        dict(
            client_id=client,
            client_secret=secret,
            refresh_token=refresh,
            grant_type="refresh_token",
        ),
    ).get("access_token")
    if not token:
        raise AuthorizationError("未取得访问令牌")
    return token


def property_name(site):
    if re.fullmatch(r"sc-domain:[a-zA-Z0-9.-]+", site):
        return site
    if not site or urlsplit(site).query or "#" in site:
        raise ValueError("请输入 GSC 资源，如 sc-domain:example.com 或 URL 前缀")
    return clean(site)


def search(db, project, site, start, end, control, log):
    site = property_name(site)
    first, last = date.fromisoformat(start), date.fromisoformat(end)
    if first > last:
        raise ValueError("起始日期不得晚于结束日期")
    token = access_token(project)
    endpoint = (
        "https://www.googleapis.com/webmasters/v3/sites/"
        + quote(site, safe="")
        + "/searchAnalytics/query"
    )
    rows = []
    while True:
        if not control():
            raise InterruptedError()
        batch = post(
            endpoint,
            dict(
                startDate=first.isoformat(),
                endDate=last.isoformat(),
                type="web",
                dataState="final",
                dimensions=DIMENSIONS,
                rowLimit=25000,
                startRow=len(rows),
            ),
            token,
        ).get("rows", [])
        for rec in batch:
            day, u, kw, country, device = rec["keys"]
            rows.append(
                dict(
                    URL=clean(u),
                    关键词=kw,
                    国家=country,
                    设备=device,
                    日期=day,
                    曝光=rec.get("impressions"),
                    点击=rec.get("clicks"),
                    排名=rec.get("position"),
                    来源="GSC API",
                    资源=site,
                )
            )
        log(f"Google 返回 {len(rows)} 条明细")
        if len(batch) < 25000:
            break
        if len(rows) >= 250000:
            raise SourceError("数据量超过单次限制，请缩短日期区间，本次未写入")
    if not control():
        raise InterruptedError()
    if rows:
        existing = db.get("搜索接口数据")
        keep = [
            x
            for x in existing
            if x["资源"] != site
            or not first.isoformat() <= x["日期"] <= last.isoformat()
        ]
        db.put("搜索接口数据", keep + rows)
    return rows


def inspect_url(db, project, site, url):
    site = property_name(site)
    u = clean(url)
    if site.startswith("sc-domain:"):
        domain = site.split(":", 1)[1].lower()
        if urlsplit(u).hostname != domain and not urlsplit(u).hostname.endswith(
            "." + domain
        ):
            raise ValueError("网址与 GSC 域名不匹配")
    elif not u.startswith(site):
        raise ValueError("网址不在指定 GSC 前缀下")
    info = (
        post(INSPECT, dict(siteUrl=site, inspectionUrl=u), access_token(project))
        .get("inspectionResult", {})
        .get("indexStatusResult")
    )
    if not info:
        raise SourceError("Google 未返回索引结果")
    result = dict(
        URL=u,
        资源=site,
        查询时间=now(),
        来源="URL Inspection API",
        **{
            k: info.get(k)
            for k in (
                "verdict",
                "coverageState",
                "robotsTxtState",
                "indexingState",
                "lastCrawlTime",
                "pageFetchState",
                "googleCanonical",
                "userCanonical",
            )
        },
    )
    db.put("Google索引", db.get("Google索引") + [result])
    return result
