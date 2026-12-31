import unittest,tempfile
from pathlib import Path
from snakelens.storage.store import DB
from snakelens.sync.engine import sync,state,history
from snakelens.sync.store import Folder


class Replication(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.a=DB(self.root/"a.db")
        self.b=DB(self.root/"b.db")
        self.store=Folder(self.root)
        self.url="https://example.org/"
        self.a.put("配置",{"AI地址":"secret","站点":self.url})
        self.a.put("关键词映射",[dict(URL=self.url,关键词="pump")])

    def test_roundtrip(self):
        info=sync(self.a,self.store)
        self.assertEqual(sync(self.a,self.store),info)
        sync(self.b,self.store,project=info["project"])
        self.assertNotIn("AI地址",self.b.get("配置"))
        self.assertEqual(self.a.get("关键词映射"),self.b.get("关键词映射"))
        self.b.put("关键词映射",[])
        sync(self.b,self.store)
        sync(self.a,self.store)
        self.assertEqual(self.a.get("关键词映射"),[])
        self.assertEqual(len(history(self.store,info["project"])),2)

    def test_corruption(self):
        info=sync(self.a,self.store)
        for name in self.store.names():
            if name.endswith(".obj"):
                self.store.put(name,b"broken")
        with self.assertRaises(ValueError):
            sync(self.b,self.store,project=info["project"])
        self.assertEqual(state(self.b),{})

    def test_full(self):
        self.a.save(self.url,"abc"*400,"",dict(URL=self.url))
        x=sync(self.a,self.store,"完整")
        sync(self.b,self.store,"完整",x["project"])
        self.assertEqual(self.b.sql("select raw from snapshots"),[("abc"*400,)])
