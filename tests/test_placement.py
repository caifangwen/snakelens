import unittest
from snakelens.audit.analysis import extract
from snakelens.audit.crawl import DEFAULT
from snakelens.audit.scoring import credit,match,coverage


class Placement(unittest.TestCase):
    def test_placement(self):
        page = extract("https://example.org/", "<title>pumps</title><main>pump</main><nav>sale</nav>", DEFAULT, {})
        row = match({"关键词":"pump","模式":"词形","目标区域":"Title"},page,DEFAULT)
        self.assertEqual(credit(row),80)
        rates = coverage([row])
        for key in ("精确命中率","变体命中率","位置命中率"):
            self.assertEqual(rates[key],100)
        self.assertEqual(rates["加权覆盖率"],80)
        excluded = match({"关键词":"sale","目标区域":"导航"},page,DEFAULT)
        self.assertEqual(excluded["状态"],"仅模板命中")
        self.assertEqual(credit(excluded),0)
        self.assertEqual(credit(match({"关键词":"sale","目标区域":"导航"},page,dict(DEFAULT,纳入模板=["导航"]))),100)

    def test_cards(self):
        html = "<main><div class='us_product_list'>" + "<article class='product'>model A</article>"*2+"</div></main>"
        fields = extract("https://example.org/shop/",html, DEFAULT,{})["区域"]
        self.assertEqual(fields["卡片数"],"1")
        self.assertEqual(fields["正文"].count("model A"),1)

    def test_specs(self):
        html="<main><form><table><tr><td>Email</td></tr></table></form><div class='moq'>50</div><p>Steel</p></main>"
        fields=extract("https://example.org/product/item",html,DEFAULT,{})["区域"]
        self.assertEqual(fields["规格"],"")
        self.assertEqual(fields["材料"],"Steel")
        self.assertEqual(fields["MOQ"],"50")
