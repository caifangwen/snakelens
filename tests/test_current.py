import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from snakelens.storage.store import DB
from snakelens.storage.current import details, sync
from snakelens.audit.analysis import extract
from snakelens.audit.crawl import DEFAULT
from snakelens.reporting.reports import build


class Current(unittest.TestCase):
    def setUp(self):
        temp = self.enterContext(tempfile.TemporaryDirectory())
        self.db = DB(Path(temp)/"project.db")
        self.a, self.b = ["https://example.org/product/"+x for x in ("a","b")]

    def save(self, url, title="Same", body="Test"):
        raw = f"<title>{title}</title><main><h1>Product</h1><p>{body}</p></main>"
        self.db.save(url,raw,"",dict(URL=url,最终地址=url,HTTP=200,XRobots="",**extract(url,raw,DEFAULT,{})))

    def test_local_update(self):
        self.save(self.a,body=f'<a href="{self.b}">Details</a>')
        self.save(self.b)
        self.assertEqual(details(self.db,self.b)["入链页面"],[self.a])
        self.assertEqual(details(self.db,self.a)["重复标题"],[self.b])
        self.save(self.a,"New")
        self.assertFalse(details(self.db,self.b)["入链页面"])
        self.assertFalse(details(self.db,self.b)["重复标题"])
        self.assertIn("Title",details(self.db,self.a)["变化字段"])
        self.db.sql("drop table page_current")
        sync(self.db)
        self.assertEqual(details(self.db,self.a)["标题"],"New")

    def test_score_cache(self):
        self.save(self.a)
        self.save(self.b)
        expected = build(self.db,True)["审计评分"]
        with patch("snakelens.reporting.reports.audit",side_effect=AssertionError("recomputed")):
            self.assertEqual(build(self.db,True)["审计评分"],expected)

    def test_recheck_does_not_replace_crawl(self):
        from snakelens.core.service import execute, Input
        self.db.reset_queue([self.b])
        response = (self.a,200,{"ETag":"v1"},b"<main><h1>Steel</h1></main>")
        with patch("snakelens.core.service.path",return_value=self.db.path), \
             patch("snakelens.audit.crawl.Client.fetch",return_value=response) as get, \
             patch("snakelens.core.service.build",side_effect=AssertionError("full report")):
            q = Input(url=self.a,render="static")
            first = execute("page recheck",q)
            self.assertEqual(first.status,"completed",first.errors)
            get.return_value = (self.a,304,{},b"")
            with patch("snakelens.audit.pipeline.prepare",side_effect=AssertionError("parsed")):
                second = execute("page recheck",q)
            self.assertEqual(second.status,"completed",second.errors)
            self.assertEqual(second.data[0]["变化字段"],[])
            self.assertEqual(get.call_count,2)
            self.assertEqual(get.call_args.args,(self.a,{"If-None-Match":"v1"}))
        self.assertEqual(self.db.sql("select url,state from queue"),[(self.b,"等待")])

    def test_series_is_observation_only(self):
        from snakelens.keywords.series import indexed, from_report
        cat = "https://example.org/product-category/pans/"
        third = "https://example.org/product/c"
        other = "https://example.org/de/product/pan"
        for url,lang,title in [(self.a,"en","Stainless Steel Pan"),
                               (self.b,"en","Stainless Steel Pot"),
                               (third,"en","Copper Pan"),(other,"de","Stainless Steel")]:
            raw=f'<html lang="{lang}"><body class="single-product"><main><h1>{title}</h1></main></body></html>'
            self.db.save(url,raw,"",dict(URL=url,最终地址=url,HTTP=200,XRobots="",**extract(url,raw,DEFAULT,{})))
        raw = '<html lang="en"><body class="tax-product_cat"><main>' + "".join(
            f'<div class="product-card"><a href="{url}">Item {i}</a></div>'
            for i,url in enumerate([self.a,self.b,third,other])) + '</main></body></html>'
        self.db.save(cat,raw,"",dict(URL=cat,最终地址=cat,HTTP=200,XRobots="",**extract(cat,raw,DEFAULT,{})))
        report = build(self.db)
        found = indexed(self.db,third)
        self.assertTrue(found)
        self.assertEqual(found,from_report(report,[third]))
        item = next(x for x in found if x["关键词"]=="stainless steel")
        self.assertEqual(item["出现页"],2)
        self.assertEqual(item["系列页"],3)
        self.assertNotIn(other,item["适用页面"])
        rule = dict(名称="系列",页面类型="产品",选中网址=item["适用页面"],策略="只看分布",
                    角色="辅助",词条=[dict(关键词=item["关键词"],类别="次要")])
        self.db.put("配置",dict(共享词组=[rule]))
        after = build(self.db)
        self.assertEqual(after["词组分布"][0]["出现页"],2)
        for field in ("蚕食线索","缺失词","审计评分","关键词映射"):
            self.assertEqual(report[field],after[field])
        self.save(self.b,"Changed")
        self.assertNotIn("stainless steel",[x["关键词"] for x in indexed(self.db,third)])
