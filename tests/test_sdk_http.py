"""Real SDK 1.0.1 HTTP contract tests against fictional loopback responses."""
import json,tempfile,threading,unittest
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit,parse_qs
from nstdata_ai_crawl import NstDataClient
from capture import capture_one,accepted_state

class SdkHttpTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.requests=[]; cls.payload={}; cls.store={}; cls.fail_storage=False
        class Handler(BaseHTTPRequestHandler):
            def log_message(self,*args): pass
            def do_POST(self):
                body=json.loads(self.rfile.read(int(self.headers['Content-Length'])))
                cls.requests.append(('POST',self.path,body,self.headers.get('x-api-key')))
                data=json.dumps({'code':200,'err':False,'data':cls.payload}).encode()
                self.send_response(200);self.send_header('Content-Length',str(len(data)));self.end_headers();self.wfile.write(data)
            def do_GET(self):
                cls.requests.append(('GET',self.path,None,self.headers.get('x-api-key')))
                if cls.fail_storage: self.send_response(503); self.end_headers(); return
                token=parse_qs(urlsplit(self.path).query).get('st',[''])[0]
                data=cls.store.get(token,b'')
                self.send_response(200); self.send_header('Content-Length',str(len(data))); self.end_headers();self.wfile.write(data)
        cls.server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
        cls.thread=threading.Thread(target=cls.server.serve_forever,daemon=True);cls.thread.start()
    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown();cls.server.server_close();cls.thread.join()
    def setUp(self):
        type(self).requests=[];type(self).store={};type(self).fail_storage=False
        type(self).payload={'status':'completed','success':True,'id':'fictional-task',
                            'data':{'truncated':False,'metadata':{'statusCode':200}}}
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.client=NstDataClient('fictional-local-token',base_url='http://127.0.0.1:'+str(self.server.server_port))
        self.addCleanup(self.client.close)
    def capture(self,formats):
        return capture_one('https://example.test/guide',Path(self.tmp.name)/'capture',formats,self.client)
    def test_actual_inline_html_and_serialized_settings(self):
        self.payload['data']['html']='<h2>Fictional guide</h2>'
        r=self.capture(['html'])
        self.assertEqual(r['status'],'accepted-observation')
        self.assertEqual(self.requests[0][0:2],('POST','/api/v1/crawl/scrape'))
        self.assertEqual(self.requests[0][2],{'url':'https://example.test/guide','formats':['html'],'onlyMainContent':False,'timeout':60000})
        self.assertEqual(self.requests[0][3],'fictional-local-token')
        self.assertEqual((Path(self.tmp.name)/'capture/page.html').read_text(),'<h2>Fictional guide</h2>')
    def test_paired_formats_single_task_and_real_reference_getters(self):
        self.payload['data'].update(htmlRef='fictional-html',markdownRef='fictional-markdown')
        self.store.update({'fictional-html':b'<h2>Guide</h2>','fictional-markdown':b'## Guide'})
        r=self.capture(['html','markdown'])
        self.assertEqual(r['status'],'accepted-observation')
        self.assertEqual(sum(x[0]=='POST' for x in self.requests),1)
        self.assertEqual(self.requests[0][2]['formats'],['html','markdown'])
        self.assertEqual([parse_qs(urlsplit(x[1]).query)['st'][0] for x in self.requests if x[0]=='GET'],['fictional-html','fictional-markdown'])
    def test_raw_reference_preserves_non_utf8_bytes(self):
        self.payload['data']['rawDataRef']='fictional-raw'; self.store['fictional-raw']=b'caf\xe9\xff'
        r=self.capture(['rawData'])
        self.assertEqual(r['status'],'accepted-observation')
        self.assertEqual(r['representation'],'rawDataRef-returned-bytes')
        self.assertEqual((Path(self.tmp.name)/'capture/page.bin').read_bytes(),b'caf\xe9\xff')
    def test_inline_raw_text_is_utf8_even_with_reference(self):
        self.payload['data'].update(rawData='Café',rawDataRef='unused')
        r=self.capture(['rawData'])
        self.assertEqual(r['status'],'accepted-observation')
        self.assertEqual(r['representation'],'sdk-inline-utf8')
        self.assertEqual((Path(self.tmp.name)/'capture/page.bin').read_bytes(),'Café'.encode('utf-8'))
        self.assertEqual(len(self.requests),1)
    def test_truncated_state_never_reads_storage(self):
        self.payload['data'].update(htmlRef='unused',truncated=True)
        self.assertEqual(self.capture(['html'])['status'],'review')
        self.assertEqual(len(self.requests),1)
    def test_missing_state_and_boolean_http_code_rejected(self):
        self.assertFalse(accepted_state('completed',True,True,False))
        del self.payload['data']['truncated']
        self.assertEqual(self.capture(['html'])['status'],'review')
        self.assertEqual(len(self.requests),1)
    def test_storage_failure_is_review_without_resubmission(self):
        self.payload['data']['htmlRef']='fictional-html';type(self).fail_storage=True
        self.assertEqual(self.capture(['html'])['status'],'review')
        self.assertEqual(sum(x[0]=='POST' for x in self.requests),1)
        self.assertEqual(sum(x[0]=='GET' for x in self.requests),1)
    def test_existing_capture_not_overwritten(self):
        out=Path(self.tmp.name)/'capture';out.mkdir();(out/'keep').write_text('original')
        with self.assertRaises(FileExistsError): self.capture(['html'])
        self.assertEqual((out/'keep').read_text(),'original');self.assertFalse(self.requests)

    def test_collector_cli_writes_usable_manifest(self):
        import os
        from unittest.mock import patch
        import encoding_check as tool
        self.payload['data'].update(html='<h2>Guide</h2>',markdown='## Guide',rawData='Guide')
        out=Path(self.tmp.name)/'cli'
        argv=['encoding_check.py','collect','--url','https://example.test/guide','--out',str(out)]

        with patch('sys.argv',argv),patch.dict(os.environ,{'NSTDATA_API_KEY':'fictional-local-token'}),patch('capture.NstDataClient',return_value=self.client):
            self.assertEqual(tool.main(),0)
        manifest=json.loads((out/'manifest.json').read_text())
        self.assertEqual(manifest['origin'],'nstdata-collection')
        self.assertEqual(manifest['pages'][0]['representation'],'sdk-inline-utf8')
