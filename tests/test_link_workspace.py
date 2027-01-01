import unittest
from snakelens.reporting.link_tree import LinkTree


class Hierarchy(unittest.TestCase):
    def test_multiple_paths_and_gaps(self):
        rows = [
            dict(URL="home",最短深度=0),dict(URL="category",最短深度=1,上级页面="home"),
            dict(URL="product",最短深度=1,上级页面="home",入链页数=2),
            dict(URL="isolated",样本孤页=True),dict(URL="deep",最短深度=4),
        ]
        def edge(a,b,region="正文",status=200):
            return dict(URL=a,目标=b,内部=True,区域=region,目标HTTP=status)
        links = [edge("home","category"),edge("home","product","导航"),
                 edge("category","product"),edge("category","product"),
                 edge("product","category"),edge("category","old",status=404),
                 edge("home","new",status=None),dict(edge("home","elsewhere"),内部=False)]
        t = LinkTree(dict(网站架构=rows,链接=links))
        self.assertEqual(t.path("product"),["home","product"])
        self.assertEqual(len(t.incoming["product"]),3)
        self.assertEqual(t.broken,{"category"})
        self.assertIn("样本无入链",t.flags["isolated"])
        self.assertIn("路径较深",t.flags["deep"])
        self.assertEqual(len(t.links),7)
        t.layout(True)
        self.assertEqual(t.path("product"),["home","category","product"])
        self.assertEqual(t.children["category"],["product"])
        self.assertEqual(len(t.links),7)

    def test_no_home(self):
        t=LinkTree(dict(网站架构=[dict(URL="a"),dict(URL="b")]))
        self.assertFalse(t.roots)
        self.assertEqual(t.detached,["a","b"])
        self.assertFalse(t.depth)
