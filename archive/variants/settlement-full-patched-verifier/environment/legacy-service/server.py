"""Run requests for the legacy NIGHTSETL pipeline.

POST /run?rundate=YYYYMMDD with a tar archive of the input files as the body.
The response body is a gzip tar archive of the output directory, and the
X-Exit-Code header holds the pipeline's exit code. X-Output-Dir is 1 when the
pipeline created its output directory.

Only plain files with simple names are taken from the archive; directories,
links and anything else are ignored. Nothing from the host is ever returned
except the files the pipeline writes to its output directory.
"""
import io
import os
import re
import shutil
import subprocess
import tarfile
import tempfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

LEGACY = "/opt/nightsetl/bin/run_settlement.sh"
NAME = re.compile(r"[A-Za-z0-9_][A-Za-z0-9._-]{0,63}")
MAX_BODY = 64 * 1024 * 1024
ENV = {"PATH": "/usr/local/bin:/usr/bin:/bin", "LC_ALL": "C", "TZ": "UTC"}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def _reply(self, code, body=b"", headers=None):
        self.send_response(code)
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/health":
            self._reply(200, b"ok\n")
        else:
            self._reply(404, b"not found\n")

    def do_POST(self):
        url = urlparse(self.path)
        if url.path != "/run":
            self._reply(404, b"not found\n")
            return
        rundate = parse_qs(url.query).get("rundate", [""])[0]
        if not re.fullmatch(r"[0-9]{8}", rundate):
            self._reply(400, b"rundate must be YYYYMMDD\n")
            return
        size = int(self.headers.get("Content-Length") or 0)
        if size > MAX_BODY:
            self._reply(413, b"input too large\n")
            return
        body = self.rfile.read(size)
        work = tempfile.mkdtemp(prefix="run.")
        try:
            indir = os.path.join(work, "in")
            outdir = os.path.join(work, "out")
            os.mkdir(indir)
            try:
                with tarfile.open(fileobj=io.BytesIO(body), mode="r:*") as tf:
                    for m in tf.getmembers():
                        name = m.name[2:] if m.name.startswith("./") else m.name
                        if not m.isfile() or not NAME.fullmatch(name):
                            continue
                        with open(os.path.join(indir, name), "wb") as fh:
                            fh.write(tf.extractfile(m).read())
            except tarfile.TarError:
                self._reply(400, b"body is not a tar archive\n")
                return
            try:
                proc = subprocess.run(["bash", LEGACY, indir, outdir, rundate], env=ENV,
                                      stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                      timeout=300, cwd=work)
                rc = proc.returncode
            except subprocess.TimeoutExpired:
                self._reply(504, b"legacy run timed out\n")
                return
            buf = io.BytesIO()
            has_out = os.path.isdir(outdir)
            with tarfile.open(fileobj=buf, mode="w:gz") as tf:
                if has_out:
                    for root, dirs, files in os.walk(outdir):
                        dirs.sort()
                        for f in sorted(files):
                            p = os.path.join(root, f)
                            if os.path.isfile(p) and not os.path.islink(p):
                                tf.add(p, arcname=os.path.relpath(p, outdir), recursive=False)
            self._reply(200, buf.getvalue(), {"X-Exit-Code": str(rc), "X-Output-Dir": "1" if has_out else "0",
                                              "Content-Type": "application/gzip"})
        finally:
            shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
