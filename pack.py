from pathlib import Path
import zipfile,json
p=Path(__file__).resolve().parent
src=p/'tacz_workshop'
catalog=json.loads((src/'catalog.json').read_text(encoding='utf8'))
langs=('zh','en','ru')
files=[src/'__init__.py',src/'i18n.py',src/'catalog.json']
for lang in langs:
 for key in catalog:
  files.append(src/'assets'/lang/(key+'.blend'))
dest=p/'TaCZ_Workshop_1.2.0.zip'
with zipfile.ZipFile(dest,'w',compression=zipfile.ZIP_DEFLATED) as z:
 for file in files:
  z.write(file,file.relative_to(p).as_posix())
with zipfile.ZipFile(dest) as z:
 assert z.testzip() is None and len(z.namelist())==3+len(catalog)*len(langs)
print(dest,dest.stat().st_size)
