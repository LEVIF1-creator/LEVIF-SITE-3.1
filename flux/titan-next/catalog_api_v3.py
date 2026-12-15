"""FLUX TITAN V3: serialize rebuilds and explicitly reject overload.
POSIX deployment; no external dependencies. Historical launchers unchanged.
"""
import argparse
import contextlib
import fcntl
import pathlib
import catalog_api_v1 as api
import catalog_api_v2 as v2

def build(root=api.ROOT, db=api.DB):
    db = pathlib.Path(db).resolve()
    # Lock before reading source data; all V3 builders use the same lock.
    with open(db.with_suffix('.build.lock'), 'a+b') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        return v2.build(pathlib.Path(root), db)

class Server(v2.BoundedServer):
    def process_request(self, request, address):
        if not self.slots.acquire(blocking=False):
            try:
                request.settimeout(0.1)
                request.sendall(b'HTTP/1.1 503 Service Unavailable\r\nConnection: close\r\nRetry-After: 2\r\nContent-Length: 0\r\n\r\n')
            except OSError:
                pass
            finally:
                self.shutdown_request(request)
            return
        try:
            # Skip V2 acquisition; its worker finalizer releases our slot.
            super(v2.BoundedServer, self).process_request(request, address)
        except BaseException:
            self.slots.release()
            raise

if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--build', action='store_true')
    p.add_argument('--port', type=int, default=8080)
    p.add_argument('--workers', type=int, default=16)
    a = p.parse_args()
    if a.build:
        print(build())
    else:
        with Server(('127.0.0.1', a.port), api.Handler, a.workers) as server:
            server.serve_forever()
