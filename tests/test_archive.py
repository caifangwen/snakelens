import tempfile, unittest
from pathlib import Path
from snakelens.storage.store import DB
from snakelens.storage.audit_archive import save_archive, views, archive_charts


class ProjectArchive(unittest.TestCase):
    def test_retention(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = DB(Path(tmp) / "test.db")
            self.assertFalse(views(db))
            row = dict(
                行=2,
                域名="example.org",
                目标="https://example.org/",
                分组="核心规划",
                类别="主词",
                关键词="pump",
                判断="仅标题命中",
                优先级="P0",
                状态="已测",
                命中=1,
                Title=1,
                H1=0,
                正文=0,
                标题="Pump",
                一级标题="",
                提示="",
            )
            rows = [
                row,
                dict(
                    row, 类别="次词", 关键词="water", 判断="未精确命中", 命中=0, Title=0
                ),
                dict(
                    row,
                    目标="https://example.org/x",
                    状态="HTTP 404",
                    判断="HTTP 404",
                    命中=None,
                    Title=None,
                    H1=None,
                    正文=None,
                ),
            ]
            save_archive(db, rows, "2026-12-30")
            with self.assertRaises(ValueError):
                save_archive(db, rows, "2026-12-31")
            import json, zlib

            self.assertEqual(len(views(db)["分类待确认"]), 1)
            db.sql(
                "create table measured_extractions(url text primary key,json_zlib blob)"
            )
            for record in (row, rows[2]):
                obj = dict(url=record["目标"], 类型="产品", 依据="Product", 置信度=90)
                db.sql(
                    "insert into measured_extractions values(?,?)",
                    record["目标"],
                    zlib.compress(json.dumps(obj).encode()),
                )
            original = views(db)
            self.assertEqual(original["实测页面类型"][0]["页面数"], 1)
            self.assertEqual(original["实测页面类型"][0]["次词覆盖率"], 0)
            self.assertEqual(original["实测页面"][1]["页面类型"], "未测")
            self.assertEqual(original["实测次词"][0]["页面类型"], "产品")
            self.assertEqual(archive_charts(original)["实测页面类型"][1], [("产品", 1)])
            db.put("关键词映射", [])
            db.save(row["目标"], "<h1>New</h1>", "", {"URL": row["目标"]})
            backup = Path(tmp) / "copy.db"
            db.backup(backup)
            restored = views(DB(backup))
            self.assertEqual(original, restored)
            self.assertEqual(len(restored["未测页面"]), 1)
            self.assertEqual(restored["实测页面"][0]["次词缺口"], ["water"])
            self.assertEqual(restored["实测概览"][0]["主词覆盖率"], 100)
            self.assertEqual(restored["实测概览"][0]["次词覆盖率"], 0)
            self.assertEqual(
                archive_charts(restored)["核心主词覆盖率"][1], [("example.org", 100)]
            )
