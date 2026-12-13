"""本機試用：python serve.py，再開 http://127.0.0.1:8790/ 。"""
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

from api.check import handler


class Local(handler, SimpleHTTPRequestHandler):
    do_GET = SimpleHTTPRequestHandler.do_GET


ThreadingHTTPServer.request_queue_size = 128
print("http://127.0.0.1:8790/")
ThreadingHTTPServer(("127.0.0.1", 8790), Local).serve_forever()
