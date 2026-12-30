import json,tempfile,threading,unittest
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from urllib.parse import urlsplit,parse_qs
from nstdata_ai_crawl import NstDataClient
from common import collect
class SdkTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.requests=[];cls.payload={};cls.storage=b'';cls.fail=False
  class Handler(BaseHTTPRequestHandler):
   def log_message(self,*args):pass
   def do_POST(self):
    body=json.loads(self.rfile.read(int(self.headers['Content-Length'])));cls.requests.append(('POST',self.path,body,self.headers.get('x-api-key')))
    data=json.dumps({'code':200,'err':False,'data':cls.payload}).encode();self.send_response(200);self.send_header('Content-Length',str(len(data)));self.end_headers();self.wfile.write(data)
   def do_GET(self):
    cls.requests.append(('GET',self.path,None,self.headers.get('x-api-key')))
    self.send_response(503 if cls.fail else 200);self.end_headers()
    if not cls.fail:self.wfile.write(cls.storage)
  cls.server=ThreadingHTTPServer(('127.0.0.1',0),Handler);cls.thread=threading.Thread(target=cls.server.serve_forever,daemon=True);cls.thread.start()
 @classmethod
 def tearDownClass(cls):cls.server.shutdown();cls.server.server_close();cls.thread.join()
 def setUp(self):
  type(self).requests=[];type(self).fail=False;type(self).storage=b'Original referenced body'
  type(self).payload={'status':'completed','success':True,'id':'fictional-task','data':{'truncated':False,'metadata':{'statusCode':200}}}
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
  self.client=NstDataClient('fictional-loopback-token',base_url='http://127.0.0.1:'+str(self.server.server_port));self.addCleanup(self.client.close)
 def capture(self,fmt='markdown'):return collect('https://docs.example.test/page',Path(self.tmp.name)/'capture',fmt,self.client)
 def test_real_markdown_serialization_and_auth(self):
  self.payload['data']['markdown']='# Fictional body';r=self.capture()
  self.assertTrue(r['success']);self.assertEqual(self.requests[0][:2],('POST','/api/v1/crawl/scrape'));self.assertEqual(self.requests[0][2],{'url':'https://docs.example.test/page','formats':['markdown'],'onlyMainContent':True,'timeout':60000});self.assertEqual(self.requests[0][3],'fictional-loopback-token')
  manifest=(Path(self.tmp.name)/'capture/pages.json').read_text();self.assertNotIn('fictional-loopback-token',manifest)
 def test_real_reference_getter(self):
  self.payload['data']['markdownRef']='original-ref';r=self.capture();self.assertTrue(r['success']);self.assertEqual((Path(self.tmp.name)/'capture/page.md').read_bytes(),self.storage)
  self.assertEqual(parse_qs(urlsplit(self.requests[1][1]).query),{'st':['original-ref']})
 def test_real_html_format(self):
  self.payload['data']['html']='<h1>Original guide</h1>';self.capture('html');self.assertEqual(self.requests[0][2]['formats'],['html']);self.assertTrue((Path(self.tmp.name)/'capture/page.html').exists())
 def test_unknown_truncation_never_gets_reference(self):
  self.payload['data'].update(markdownRef='original-ref');del self.payload['data']['truncated'];self.capture();self.assertEqual(len(self.requests),1);self.assertFalse((Path(self.tmp.name)/'capture/page.md').exists())
 def test_failed_target_not_accepted(self):
  self.payload['data'].update(markdown='Error');self.payload['data']['metadata']['statusCode']=404;self.capture();self.assertFalse((Path(self.tmp.name)/'capture/page.md').exists())
 def test_storage_failure_no_resubmission(self):
  self.payload['data']['markdownRef']='original-ref';type(self).fail=True;r=self.capture();self.assertFalse(r['success']);self.assertEqual([x[0] for x in self.requests],['POST','GET'])
 def test_no_output_overwrite(self):
  out=Path(self.tmp.name)/'capture';out.mkdir()
  with self.assertRaises(FileExistsError):self.capture()
  self.assertFalse(self.requests)
 def test_query_credentials_not_submitted(self):
  for url in ['https://u:p@example.test/page','https://example.test/?token=fictional','https://example.test/#secret']:
   with self.subTest(url=url),self.assertRaises(ValueError):collect(url,Path(self.tmp.name)/'rejected',client=self.client)
  self.assertFalse(self.requests)
