import unittest
from snakelens.keywords.series_review import review


class SeriesReview(unittest.TestCase):
    def test_roles_gaps_and_directions(self):
        cat, a, b, c, bad = ["https://test.org/" + x for x in "xabcd"]
        report = dict(
            页面清单=[dict(URL=cat, 类型="产品分类", Title="Chef knife", 产品链接=[a,b,c,bad]),
                      *[dict(URL=u, 类型="产品", HTTP=404 if u==bad else 200) for u in (a,b,c,bad)]],
            内容区域=[dict(URL=u, 区域="H1", 内容="Chef knife") for u in (a,b,c)] +
                     [dict(URL=u, 区域="材料", 内容="Carbon steel") for u in (a,b)],
            链接=[dict(URL=a,目标=b,内部=True)],
            关键词映射=[dict(URL=c,关键词="Carbon steel")])
        words, links = review(report,c)
        rows = {r["关键词"]: r for r in words}
        self.assertEqual(rows["carbon steel"]["当前页"],"候选区未检出")
        self.assertEqual(rows["carbon steel"]["覆盖"],"2/3")
        self.assertIsNone(rows["carbon steel"]["建议主页面"])
        self.assertEqual(rows["chef knife"]["建议主页面"],cat)
        _, links = review(report,a)
        pairs = {(r["URL"],r["目标"]) for r in links}
        self.assertIn((b,a),pairs)
        self.assertIn((a,cat),pairs)
        self.assertNotIn((a,b),pairs)
        self.assertEqual(len(review(report,cat)[1]),3)
