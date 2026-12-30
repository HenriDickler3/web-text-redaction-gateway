"""Bounded original observation files and an optional SDK collector."""
import argparse,hashlib,json,os,re
from pathlib import Path
from urllib.parse import urlsplit
from datetime import datetime,timezone
from nstdata_ai_crawl import NstDataClient,ScrapeRequestDto
MAX_BYTES=1024*1024
def read(path):
 with Path(path).open('rb') as stream:raw=stream.read(MAX_BYTES+1)
 if len(raw)>MAX_BYTES:raise ValueError('input exceeds local limit')
 return raw.decode('utf-8','strict')
def load(path):return json.loads(read(path))
def dump(path,value):
 with Path(path).open('x') as stream:json.dump(value,stream,indent=2,ensure_ascii=True);stream.write('\n')
def safe_file(base,path):
 if not isinstance(path,str) or Path(path).is_absolute():raise ValueError('invalid relative body path')
 target=(Path(base)/path).resolve()
 if not target.is_relative_to(Path(base).resolve()):raise ValueError('body path escapes manifest directory')
 return target
def accepted(row):return row.get('task_status')=='completed' and row.get('success') is True and type(row.get('http_status')) is int and 200<=row['http_status']<300 and row.get('truncated') is False
def public_url(value):
 u=urlsplit(value)
 if u.scheme!='https' or not u.hostname or u.username or u.password or u.query or u.fragment:raise ValueError('use an authorized HTTPS URL without credentials, query or fragment')
 return value
def observations(path,fmt='markdown'):
 manifest=load(path);pages=manifest.get('pages')
 if not isinstance(pages,list) or not 1<=len(pages)<=10:raise ValueError('provide 1 to 10 observations')
 result=[]
 for index,row in enumerate(pages,1):
  if not isinstance(row,dict):raise ValueError('observation must be an object')
  record={'page':index,'accepted':False,'reason':'incomplete_observation'};body=None
  if accepted(row) and row.get('format')==fmt:
   try:
    public_url(row['url']);body=read(safe_file(Path(path).parent,row['path']))
    if not body.strip():raise ValueError('empty body')
    record.update(accepted=True,reason=None,url=row['url'])
   except (ValueError,OSError,KeyError):record['reason']='unusable_body'
  result.append((record,body if record['accepted'] else None))
 return result
def collect(url,destination,fmt='markdown',client=None):
 public_url(url);out=Path(destination);out.mkdir(parents=True,exist_ok=False)
 row={'url':url,'format':fmt,'path':'page.'+('md' if fmt=='markdown' else 'html'),'task_status':None,'success':None,'http_status':None,'truncated':None}
 owned=client is None
 try:
  if owned:
   token=os.environ.get('NSTDATA_API_KEY')
   if not token:raise ValueError('missing key')
   client=NstDataClient(token,max_response_bytes=MAX_BYTES)
  result=client.submit_scrape_task_sync(ScrapeRequestDto(url=url,formats=[fmt],onlyMainContent=True,timeout=60000))
  data=result.data;meta=getattr(data,'metadata',None)
  row.update(task_status=result.status,success=result.success,http_status=getattr(meta,'statusCode',None),truncated=getattr(data,'truncated',None))
  if accepted(row):
   body=getattr(data,'get_'+fmt)()
   if not isinstance(body,str) or not body.strip() or len(body.encode())>MAX_BYTES:raise ValueError('unusable content')
   (out/row['path']).write_text(body)
 except Exception:
  row.update(task_status='review',success=False)
 finally:
  if owned and client is not None:client.close()
 dump(out/'pages.json',{'origin':'nstdata-collection','pages':[row]})
 return row
def cli_collect(fmt='markdown'):
 p=argparse.ArgumentParser(description='Collect one approved page; no automatic resubmission.');p.add_argument('--url',required=True);p.add_argument('--out',required=True);a=p.parse_args()
 try:r=collect(a.url,a.out,fmt)
 except Exception:p.exit(1,'Collection failed; inspect inputs privately.\n')
 print('accepted' if accepted(r) else 'review');return 0 if accepted(r) else 2
