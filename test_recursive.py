import contextlib
import io
import threading
import unittest
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from crawl import crawl_page, normalize_url
from net import Fetcher
class TestRecursive(unittest.TestCase):
    def test_actual_loopback_graph(self):
        class H(BaseHTTPRequestHandler):
            calls=[]
            def log_message(self,*args): pass
            def do_GET(self):
                H.calls.append(self.path)
                pages={"/":'<h1>Root</h1><a href="/a">A</a><a href="/a#again">Dup</a><a href="https://example.invalid/">External</a>',
                       "/a":'<h1>A</h1><a href="/b">B</a><a href="/">Cycle</a>',
                       "/b":'<h1>B</h1><a href="/a">Cycle</a>'}
                if self.path not in pages:
                    self.send_error(404);return
                body=pages[self.path].encode()
                self.send_response(200);self.send_header("Content-Type","text/html");self.send_header("Content-Length",str(len(body)));self.end_headers();self.wfile.write(body)
        server=ThreadingHTTPServer(("127.0.0.1",0),H)
        t=threading.Thread(target=server.serve_forever,daemon=True);t.start()
        try:
            base=f"http://127.0.0.1:{server.server_port}/"
            with contextlib.redirect_stdout(io.StringIO()):
                data=crawl_page(base,local=True,_fetcher=Fetcher(local=True,max_requests=12))
            self.assertEqual(H.calls,["/","/a","/b"])
            self.assertEqual(set(data),{normalize_url(base+x) for x in ("","a","b")})
        finally:
            server.shutdown();server.server_close();t.join(timeout=2)
