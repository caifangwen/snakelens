from pathlib import Path
import tempfile,os,json,subprocess,shutil
base=Path("dist/WebsiteSEOAuditor").resolve()
with tempfile.TemporaryDirectory(prefix="审计 验证 ") as d:
 os.environ['SEO_HOME']=str(Path(d)/'data')
 dest=Path(d)/'程序 目录'
 shutil.copytree(base,dest)
 exe=dest/'seo.exe'
 os.environ['PATH']=str(Path(os.environ['SystemRoot'])/'System32')
 def run(args,code=0):
  p=subprocess.run([str(exe),*args],capture_output=True,timeout=120,cwd=d)
  assert p.returncode==code,(p.stdout[:500],p.stderr[:500])
  return json.loads(p.stdout)
 result=run(['audit','page','--url','https://example.com/','--keywords','example domain,demonstration','--render','dynamic','--verbose'])
 assert result['data'][0]['覆盖']==1
 print('Edge real URL frozen',result['data'][0]['覆盖'])
 assert run(['crawl','page','--url','http://127.0.0.1/'],3)['errors']
 assert run(['semantic','analyze'],9)['errors']
 assert run(['keywords','analyze','--url','https://example.com/','--keywords','documentation','--fields','精确'])['data'][0]['精确']>0
 report=Path(d)/'结果.xlsx'
 run(['report','export','--output',str(report)])
 assert report.stat().st_size>5000
 subprocess.run([str(dest/'WebsiteSEOAuditor.exe'),'--smoke'],env=dict(os.environ,QT_QPA_PLATFORM='offscreen'),check=True,timeout=60,cwd=d)
 print('Chinese path, clean PATH, private IP, model error, workbook and GUI OK')

