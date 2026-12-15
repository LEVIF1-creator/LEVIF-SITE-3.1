"""Additive hardened launcher for catalog_api_v1. Python 3.10+.
Run with --build to rebuild, otherwise serve on loopback.
"""
import argparse
import os
import pathlib
import tempfile
import threading
from http.server import ThreadingHTTPServer
import catalog_api_v1 as api

def build(root=api.ROOT, db=api.DB):
    db = pathlib.Path(db).resolve()
    # Unique staging directory on the same filesystem; never share v1's tmp file.
    with tempfile.TemporaryDirectory(prefix='.catalog-build-', dir=db.parent) as stage:
        candidate = pathlib.Path(stage) / 'index.sqlite'
        count = api.build(root, candidate)
        os.replace(candidate, db)
        return count

class BoundedServer(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 64
    def __init__(self, address, handler, workers=16):
        if not 1 <= workers <= 128:
            raise ValueError('invalid worker limit')
        self.slots = threading.BoundedSemaphore(workers)
        super().__init__(address, handler)
    def get_request(self):
        sock, address = super().get_request()
        sock.settimeout(10)
        return sock, address
    def process_request(self, request, address):
        if not self.slots.acquire(blocking=False):
            self.shutdown_request(request)
            return
        try:
            super().process_request(request, address)
        except BaseException:
            self.slots.release()
            raise
    def process_request_thread(self, request, address):
        try:
            super().process_request_thread(request, address)
        finally:
            self.slots.release()

if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--build', action='store_true')
    p.add_argument('--port', type=int, default=8080)
    p.add_argument('--workers', type=int, default=16)
    a = p.parse_args()
    if a.build:
        print(build())
    else:
        with BoundedServer(('127.0.0.1', a.port), api.Handler, a.workers) as server:
            server.serve_forever()
