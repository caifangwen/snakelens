from PyInstaller.utils.hooks import collect_data_files,copy_metadata
datas=[('schema.sql','.')]+collect_data_files('jieba')+copy_metadata('mcp')+copy_metadata('typer')+copy_metadata('google-auth-oauthlib')+copy_metadata('google-auth')
a=Analysis(['main.py','cli.py'],datas=datas,hiddenimports=['lxml._elementpath','rapidfuzz.fuzz','rapidfuzz.distance','pydantic_core','playwright.sync_api'],excludes=['black','tkinter','pytest','IPython'])
pyz=PYZ(a.pure)
def entry(name,script,console):
 return EXE(pyz,[*a.scripts[:-2],script],[],exclude_binaries=True,name=name,console=console,upx=False)
gui=entry('WebsiteSEOAuditor',a.scripts[-2],False)
cli=entry('seo',a.scripts[-1],True)
COLLECT(gui,cli,a.binaries,a.datas,upx=False,name='WebsiteSEOAuditor')
