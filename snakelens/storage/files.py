import csv, html, re
from pathlib import Path
import openpyxl as xl
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter
from snakelens.storage.store import dump
from snakelens.audit.crawl import clean


def fmt(x):
    return "" if x is None else dump(x) if isinstance(x, (dict, list)) else str(x)


def safe(x):
    if not isinstance(x, str):
        return x if isinstance(x, (int, float)) else safe(fmt(x))
    x = re.sub("[\x00-\x08\x0b-\x0c\x0e-\x1f]", "", x)
    return "'" + x if x.strip().startswith(("=", "+", "-", "@")) else x


def fields(rows):
    return list(dict.fromkeys(k for x in rows for k in x))


def export(path, data):
    path = Path(path)
    ext = path.suffix.lower()
    if ext == ".json":
        return path.write_text(dump(data), "utf8")
    if ext == ".csv":
        rows = next(iter(data.values()))
        with path.open("w", encoding="utf-8-sig", newline="") as f:
            w = csv.writer(f)
            keys = fields(rows)
            w.writerow(list(map(safe, keys)))
            for x in rows:
                w.writerow([safe(x.get(k)) for k in keys])
        return
    if ext == ".html":

        def tr(values):
            return (
                "<tr>"
                + "".join("<td>" + html.escape(fmt(v)) + "</td>" for v in values)
                + "</tr>"
            )

        with path.open("w", encoding="utf8") as f:
            f.write(
                "<meta charset=utf-8><style>body{font:14px sans-serif}td{padding:8px;max-width:420px;overflow-wrap:anywhere}tr:first-child{background:#143250;color:white}tr:nth-child(even){background:#eef5f9}</style>"
            )
            for title, rows in data.items():
                keys = fields(rows)
                f.write("<h2>" + html.escape(title) + "</h2><table>" + tr(keys))
                for x in rows:
                    f.write(tr(x.get(k) for k in keys))
                f.write("</table>")
        return
    wb = xl.Workbook()
    wb.remove(wb.active)
    for title, rows in data.items():
        ws = wb.create_sheet(title)
        keys = fields(rows)
        if not keys:
            ws.append(["暂无数据"])
            continue
        ws.append(list(map(safe, keys)))
        for i, cell in enumerate(ws[1], 1):
            cell.fill = PatternFill("solid", fgColor="153959")
            cell.font = Font(color="FFFFFF", bold=True)
            ws.column_dimensions[get_column_letter(i)].width = (
                46 if cell.value == "URL" else 20
            )
        for j, x in enumerate(rows, 2):
            ws.append([safe(x.get(k)) for k in keys])
            if fmt(x.get("URL")).startswith(("https://", "http://")):
                ws.cell(j, keys.index("URL") + 1).hyperlink = x["URL"]
            if "状态" in x:
                ws.cell(j, keys.index("状态") + 1).fill = PatternFill(
                    "solid", fgColor="FCE0CC" if x["状态"] == "未覆盖" else "DBEBF7"
                )
        ws.freeze_panes = "B2"
        ws.auto_filter.ref = ws.dimensions
    wb.save(path)


def read(path, sheet=None, header_only=False):
    p = Path(path)
    if p.suffix.lower() == ".json":
        import json
        from snakelens.reporting.search import organic
        rows = list(organic(json.loads(p.read_text("utf-8-sig"))))
        if not rows:
            raise ValueError("未找到自然排名")
        return rows
    if p.suffix.lower() == ".xlsx":
        w = xl.load_workbook(p, read_only=True, data_only=True)
        try:
            it = (w[sheet] if sheet else w.active).values
            rows = [next(it, ())] if header_only else list(it)
        finally:
            w.close()
    else:
        with p.open(encoding="utf-8-sig", newline="") as f:
            it = csv.reader(f)
            rows = [next(it, ())] if header_only else list(it)
    if not rows or not rows[0]:
        return []
    if fmt(rows[0][0]).startswith(("https://", "http://")):
        return [{"URL": clean(x[0])} for x in rows if x]
    keys = [
        {
            "Keyword": "关键词",
            "Page": "URL",
            "Query": "关键词",
            "Date": "日期",
            "Country": "国家",
            "Device": "设备",
            "Page URL": "URL",
            "Average Position": "排名",
            "Clicks": "点击",
            "Position": "排名",
            "Impressions": "曝光",
            "Keyword Type": "类别",
            "Weight": "权重",
            "url": "URL",
        }.get(k, k)
        for k in rows[0]
    ]
    if header_only:
        return [str(k) for k in keys if k]
    return [
        {k: fmt(x).strip() for k, x in zip(keys, r) if k} for r in rows[1:] if any(r)
    ]


KEYWORD_COLUMNS = set(
    "产品 语义 技术参数 应用场景 核心 辅助 次要 规格 问题 商业 采购 交易 分类 型号 属性 服务 行业 应用 信息 长尾 品牌 地域 对比 主词 次词 主关键词 次要关键词 Primary Secondary Commercial Procurement Transactional Category Model Specification Attribute Service Industry Application Informational Question Long-tail Brand".split()
)


def mapped_rows(path, sheet, url_key, selected):
    from snakelens.audit.scoring import ALIASES

    for row in read(path, sheet):
        url = row.get(url_key, "").strip()
        if not url:
            continue
        for key, cat in selected.items():
            raw = row.get(key, "")
            if not raw:
                continue
            if key == "关键词" or cat == "按行读取":
                yield {
                    **{
                        k: row[k]
                        for k in "角色 类别 意图 权重 目标区域 变体 模式 审核 来源 备注 优先级".split()
                        if row.get(k)
                    },
                    "URL": url,
                    "关键词": raw,
                    "类别": (
                        (row.get("类别") or "核心")
                        if cat in ("关键词", "按行读取")
                        else cat
                    ),
                }
            else:
                for term in re.split(
                    (
                        r"\n"
                        if key in ("主关键词", "主词")
                        else (
                            r"[|\n]"
                            if key in ("次要关键词", "次词")
                            else r"[,;，；|\n]"
                        )
                    ),
                    raw,
                ):
                    if term.strip():
                        yield dict(
                            URL=url, 关键词=term.strip(), 类别=ALIASES.get(cat, cat)
                        )


def parse(rows, kind):
    out = []
    for x in rows:
        x = dict(x)
        if x.get("URL"):
            x["URL"] = clean(x["URL"])
        else:
            x["URL"] = ""
        if kind == "关键词映射":
            x.pop("映射ID", None)
            if "关键词" in x and not x["关键词"].strip():
                raise ValueError("单行映射缺少关键词")
            if not x.get("关键词"):
                for cat, t in x.items():
                    if cat.removesuffix(" Keyword") in KEYWORD_COLUMNS:
                        for k in re.split("[,;，；|\n]", t):
                            if k.strip():
                                out.append(
                                    dict(
                                        URL=x["URL"],
                                        类别=cat.replace(" Keyword", ""),
                                        关键词=k.strip(),
                                    )
                                )
                continue
            import math

            if x.get("模式") == "正则":
                import regex

                try:
                    regex.compile("(?:" + x["关键词"] + ")")
                except regex.error:
                    raise ValueError("关键词正则表达式无效") from None
            if (
                not math.isfinite(float(x.get("权重") or 1))
                or float(x.get("权重") or 1) < 0
            ):
                raise ValueError("权重不能为负")
        elif kind == "GSC":
            import math

            if not x["URL"]:
                raise ValueError("GSC 缺少页面 URL，请使用 URL 级明细表")
            for field in ("曝光", "点击", "排名"):
                if x.get(field) not in (None, ""):
                    value = float(x[field])
                    if not math.isfinite(value) or value < 0:
                        raise ValueError("GSC 数值无效 " + field)
        elif kind == "竞品":
            x["本站"] = clean(x["本站"])
        out.append(x)
    return out


if __name__ == "__main__":
    Path("templates").mkdir(exist_ok=True)
    for filename, (title, keys) in {
        "URL": ("URL", "URL"),
        "keyword-mapping": ("关键词映射", "URL 关键词 类别 意图 权重 目标区域 变体 模式 审核 来源 备注"),
        "multi-column-mapping": ("多列映射", "URL 核心 辅助 规格 问题"),
        "competitors": ("竞品", "URL 本站"),
        "GSC": ("GSC", "URL 关键词 点击 曝光 排名 日期 国家 设备"),
        "SERP": ("SERP", "关键词 URL 排名 国家 设备 日期 来源"),
    }.items():
        export(f"templates/{filename}.xlsx", {title: [dict.fromkeys(keys.split(), "")]})
