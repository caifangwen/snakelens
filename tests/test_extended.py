import unittest,os,tempfile,threading,time,subprocess,sys
from pathlib import Path
from snakelens.audit.crawl import DEFAULT,extract
from snakelens.audit.scoring import match
from snakelens.reporting.reports import build
from snakelens.storage.store import DB
class More(unittest.TestCase):
 def test_area(self):
  p=extract('https://x.com/','<main><div class="product-card"><div class="product-card">Tea</div></div><div class="product-card">Tea</div><span>length: 50 mm</span></main>',DEFAULT,{})
  self.assertEqual(p['区域']['正文'].count('Tea'),1)
  self.assertEqual(match(dict(关键词='length 5 cm',模式='单位'),p,DEFAULT)['变体次数'],1)
 def test_failed(self):
  p=extract('https://site.com/','<main>Test</main>',DEFAULT,{})
  self.assertEqual(match(dict(关键词='zzzz',模式='语义'),p,DEFAULT)['状态'],'未执行检测')
 def test_chinese(self):
  p=extract('https://site.com/','<main>工业水泵和水泵</main>',DEFAULT,{})
  self.assertEqual(match(dict(关键词='水泵'),p,DEFAULT)['精确'],2)
 def test_custom(self):
  p=extract('https://site.com/test','<main><span>Ref</span></main>',dict(DEFAULT,分类={'自定义':'test'},区域={'自定义':{'引用':'xpath://span'}}),{})
  self.assertEqual(p['区域']['引用'],'Ref')
 def test_crawled(self):
  d=build(DB('real.db'))
  self.assertEqual(len(d['审计评分']),3)
  self.assertEqual(len(d['关键词分布']),3)

