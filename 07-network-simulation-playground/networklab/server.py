"""Local-only HTTP server, no third-party dependencies."""
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
import json, threading
from .simulator import SCENARIOS, run
WEB=Path(__file__).resolve().parents[1]/'web'
LOCK=threading.BoundedSemaphore(2)
class Handler(SimpleHTTPRequestHandler):
    def __init__(self,*args,**kwargs): super().__init__(*args,directory=str(WEB),**kwargs)
    def json(self,status,body):
        data=json.dumps(body,allow_nan=False).encode(); self.send_response(status); self.send_header('Content-Type','application/json'); self.send_header('Content-Length',str(len(data))); self.send_header('Cache-Control','no-store'); self.end_headers(); self.wfile.write(data)
    def do_GET(self):
        if self.path=='/api/scenarios': self.json(200,SCENARIOS)
        elif self.path=='/api/health': self.json(200,{'status':'ok'})
        else: super().do_GET()
    def do_POST(self):
        if self.path!='/api/run': self.json(404,{'error':'Not found'}); return
        if self.headers.get_content_type()!='application/json': self.json(415,{'error':'Expected JSON'}); return
        if not LOCK.acquire(blocking=False): self.json(429,{'error':'Two simulations already running'}); return
        try:
            n=int(self.headers.get('Content-Length','0'))
            if not 0<n<=16384: raise ValueError('Invalid request length')
            body=json.loads(self.rfile.read(n))
            if not isinstance(body,dict): raise ValueError('Expected object')
            self.json(200,run(body.get('scenario'),body.get('params',{})))
        except (ValueError,TypeError) as e: self.json(400,{'error':str(e)})
        finally: LOCK.release()
def serve(port=8000):
    server=ThreadingHTTPServer(('127.0.0.1',port),Handler); print(f'Network Simulation Playground: http://127.0.0.1:{port}',flush=True)
    try: server.serve_forever()
    except KeyboardInterrupt: pass
    finally: server.server_close()
