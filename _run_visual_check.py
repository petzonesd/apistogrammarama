#!/usr/bin/env python3
"""Run an in-process HTTP server (daemon thread) and then visual_check.py against it."""
import socketserver
import http.server
import threading
import runpy
import os
import time

os.chdir(os.path.dirname(os.path.abspath(__file__)))

class Handler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format, *args):
        pass

httpd = socketserver.TCPServer(("127.0.0.1", 8911), Handler)
t = threading.Thread(target=httpd.serve_forever, daemon=True)
t.start()
time.sleep(0.3)

try:
    runpy.run_path("visual_check.py", run_name="__main__")
finally:
    httpd.shutdown()
