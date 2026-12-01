import json, threading, unittest
from http.server import ThreadingHTTPServer
from urllib.request import urlopen, Request
from urllib.error import HTTPError
from networklab.server import Handler

class ServerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
        cls.thread=threading.Thread(target=cls.server.serve_forever,daemon=True);cls.thread.start()
        cls.base=f'http://127.0.0.1:{cls.server.server_port}'
    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown();cls.server.server_close();cls.thread.join()
    def get(self,path):
        with urlopen(self.base+path,timeout=5) as r: return r.read()
    def post(self,data):
        req=Request(self.base+'/api/run',data=json.dumps(data).encode(),headers={'Content-Type':'application/json'})
        with urlopen(req,timeout=5) as r: return json.load(r)
    def test_static_assets(self):
        self.assertIn(b'Network Simulation Playground',self.get('/'))
        self.assertIn(b'async function execute',self.get('/app.js'))
        self.assertIn(b'--accent',self.get('/style.css'))
    def test_health_schema(self):
        self.assertEqual(json.loads(self.get('/api/health')),{'status':'ok'})
        self.assertEqual(len(json.loads(self.get('/api/scenarios'))),5)
    def test_run_all(self):
        for s in json.loads(self.get('/api/scenarios')):
            with self.subTest(s=s):
                result=self.post({'scenario':s});self.assertEqual(result['scenario'],s);self.assertTrue(result['flows'])
    def test_bad_request(self):
        with self.assertRaises(HTTPError) as ctx:self.post({'scenario':'bottleneck','params':{'capacity':0}})
        self.assertEqual(ctx.exception.code,400)
if __name__=='__main__':unittest.main()
