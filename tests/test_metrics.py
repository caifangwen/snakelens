import unittest
from PySide6.QtWidgets import QApplication
from snakelens.ui.metrics import Metrics


class StatusMetrics(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_values_and_actions(self):
        clicked = []
        stats = Metrics(clicked.append)
        self.addCleanup(stats.close)
        stats.refresh((1200, 0, 10, "", "0.0", 0, 2))
        self.assertEqual([a.text().split("\t")[1] for a in stats.menu().actions()],
                         ["1,200", "0", "10", "—", "0.0", "0", "2"])
        for action in stats.menu().actions():
            action.trigger()
        self.assertEqual(clicked, ["全部页面", "已检测", "关键词映射", "覆盖率",
                                   "审计评分", "待优化", "我的待办"])
        stats.show_notice("正在读取")
        self.assertFalse(stats.isEnabled())
        stats.refresh((0, 0, 0, "", "", 0, 0))
        self.assertTrue(stats.isEnabled())
        self.assertLessEqual(stats.height(), 20)
