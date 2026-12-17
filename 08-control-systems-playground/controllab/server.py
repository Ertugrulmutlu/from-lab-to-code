import argparse,json
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from .model import simulate,DEFAULT,config
ROOT=Path(__file__).resolve().parents[1]/'web'
class Handler(BaseHTTPRequestHandler):
    def send(self,data,status=200,ctype='application/json'):
        if not isinstance(data,bytes): data=json.dumps(data,allow_nan=False).encode()
        self.send_response(status); self.send_header('Content-Type',ctype); self.send_header('Content-Length',str(len(data))); self.send_header('Cache-Control','no-store'); self.end_headers(); self.wfile.write(data)
    def do_GET(self):
        if self.path=='/api/health': return self.send({'status':'ok','engine':'RK4 / sampled feedback'})
        if self.path=='/api/defaults': return self.send(DEFAULT)
        assets={'/':('index.html','text/html'),'/app.js':('app.js','application/javascript'),'/style.css':('style.css','text/css')}
        if self.path in assets:
            name,mime=assets[self.path]; return self.send((ROOT/name).read_bytes(),ctype=mime+'; charset=utf-8')
        self.send({'error':'Not found'},404)
    def do_POST(self):
        if self.path!='/api/run': return self.send({'error':'Not found'},404)
        try:
            n=int(self.headers.get('Content-Length','0'))
            if not 0<n<=16384: raise ValueError('Invalid request size')
            raw=json.loads(self.rfile.read(n)); self.send(simulate(raw))
        except (ValueError,TypeError,OverflowError) as e: self.send({'error':str(e)},400)
def main():
    p=argparse.ArgumentParser(description='Local control systems playground'); p.add_argument('--serve',action='store_true'); p.add_argument('--port',type=int,default=8000); a=p.parse_args(); server=ThreadingHTTPServer(('127.0.0.1',a.port),Handler); print(f'Control Systems Playground: http://127.0.0.1:{a.port}',flush=True)
    try: server.serve_forever()
    except KeyboardInterrupt: pass
    finally: server.server_close()
