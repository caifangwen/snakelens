import tempfile
import unittest
from pathlib import Path

from snakelens.reporting import optimization
from snakelens.storage.store import DB
from snakelens.ui.action_center import pending, report


class ActionCenter(unittest.TestCase):
    def test_pending(self):
        tasks = [dict(任务ID=str(i), 状态=status, URL="a", 问题="Title")
                 for i, status in enumerate(optimization.STATES)]
        self.assertEqual([x["任务ID"] for x in pending(tasks)], ["3", "2", "1", "0"])
        self.assertNotIn("下一步", tasks[0])

    def test_search_task(self):
        with tempfile.TemporaryDirectory() as directory:
            db = DB(Path(directory) / "demo.db")
            url = "https://example.org/"
            db.put("GSC", [dict(URL=url, 关键词="test", 排名=8, 曝光=200)])
            rows = report(db, "搜索机会", {}, lambda: True)
            task, = optimization.add(db, rows)
            self.assertFalse(optimization.add(db, rows))
            ids = [task["任务ID"]]
            with self.assertRaises(ValueError):
                optimization.change(db, ids, "人工确认", {"页面清单": []})
            data = {"页面清单": [dict(URL=url, 版本=1)]}
            with self.assertRaises(ValueError):
                optimization.change(db, ids, "", data)
            optimization.change(db, ids, "人工确认", data)
            self.assertFalse(pending(optimization.entries(db)))

    def test_change_evidence(self):
        with tempfile.TemporaryDirectory() as directory:
            db = DB(Path(directory) / "demo.db")
            for value in ("index", "noindex"):
                db.save("https://example.org/", "", "", dict(Robots=value))
            row, = report(db, "快照变化", {}, lambda: True)
            self.assertEqual(row["问题"], "新增禁止索引")
            self.assertEqual((row["上版"], row["版本"]), (1, 2))
