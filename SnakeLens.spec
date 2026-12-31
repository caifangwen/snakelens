from PyInstaller.utils.hooks import collect_data_files,copy_metadata
datas=[('snakelens/schema.sql','snakelens'), ('snakelens/assets','snakelens/assets')]+collect_data_files('jieba')+collect_data_files('botocore')+collect_data_files('boto3')+copy_metadata('mcp')+copy_metadata('typer')+copy_metadata('google-auth-oauthlib')+copy_metadata('google-auth')
a=Analysis(['main.py','cli.py','mcp_entry.py'],datas=datas,hiddenimports=['lxml._elementpath','rapidfuzz.fuzz','rapidfuzz.distance','pydantic_core','playwright.sync_api'],excludes=['black','tkinter','pytest','IPython'])
pyz=PYZ(a.pure)
def entry(name,script,console):
 return EXE(pyz,[*a.scripts[:-3],script],[],exclude_binaries=True,name=name,icon='assets/SnakeLens.ico',console=console,upx=False)
gui=entry('SnakeLens',a.scripts[-3],False)
cli=entry('snakelens-cli',a.scripts[-2],True)
mcp=entry('snakelens-mcp',a.scripts[-1],True)
COLLECT(gui,cli,mcp,a.binaries,a.datas,upx=False,name='SnakeLens')
