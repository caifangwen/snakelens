"""Read-only validation of the latest page for each URL in a local project."""
import json,sqlite3,sys
from collections import defaultdict,Counter
from pathlib import Path
from snakelens.audit.crawl import DEFAULT
from snakelens.audit.scoring import match,audit

conn=sqlite3.connect(Path(sys.argv[1]).resolve().as_uri()+"?mode=ro",uri=True)
records=dict(conn.execute("select kind,items from records where kind in ('配置','关键词映射')"))
config={**DEFAULT,**json.loads(records.get("配置","{}"))}
mapping=defaultdict(list)
for item in json.loads(records["关键词映射"]):
    mapping[item["URL"]].append(item)
states=Counter()
tested=0
for url,raw in conn.execute("select url,data from snapshots where id in (select max(id) from snapshots group by url)"):
    page=json.loads(raw)
    rows=[match(r,page,config) for r in mapping.pop(url,[])]
    states.update(x["状态"] for x in rows)
    if page.get("错误"):
        continue
    score=audit(page,rows,config)
    assert score["评分"] is None or 0<=score["评分"]<=100
    assert all(x["建议"] for x in score.get("明细",[]) if x.get("可提升分值"))
    tested+=1
assert tested>0
print("valid pages",tested,"mapped terms",states.total(),"unassigned",sum(map(len,mapping.values())),states)
conn.close()
