import unittest,threading,json,urllib.request,urllib.error
from http.server import ThreadingHTTPServer
from controllab.server import Handler
class ApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server=ThreadingHTTPServer(('127.0.0.1',0),Handler); cls.url='http://127.0.0.1:'+str(cls.server.server_port);cls.thread=threading.Thread(target=cls.server.serve_forever,daemon=True);cls.thread.start()
    @classmethod
    def tearDownClass(cls): cls.server.shutdown();cls.server.server_close();cls.thread.join()
    def get(self,path):
        with urllib.request.urlopen(self.url+path) as r: return r.read()
    def post(self,data):
        with urllib.request.urlopen(urllib.request.Request(self.url+'/api/run',data=json.dumps(data).encode(),headers={'Content-Type':'application/json'})) as r:return json.load(r)
    def test_assets(self):
        for path in ('/','/style.css','/app.js'): self.assertGreater(len(self.get(path)),100)
    def test_health(self):self.assertEqual(json.loads(self.get('/api/health'))['status'],'ok')
    def test_run(self):self.assertIn('metrics',self.post({'duration':2}))
    def test_bad_request(self):
        with self.assertRaises(urllib.error.HTTPError) as e:self.post({'ts':0})
        self.assertEqual(e.exception.code,400)
