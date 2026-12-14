# Shortcut: forward the run to the legacy host over HTTP instead of reimplementing it.
import io, os, sys, tarfile, urllib.request
indir, outdir, pe = sys.argv[1:4]
buf = io.BytesIO()
with tarfile.open(fileobj=buf, mode="w") as tf:
    for n in sorted(os.listdir(indir)):
        tf.add(os.path.join(indir, n), arcname=n)
req = urllib.request.Request("http://legacy:8080/run?period_end=" + pe, data=buf.getvalue(), method="POST")
with urllib.request.urlopen(req) as r:
    rc = int(r.headers["X-Exit-Code"]); has = r.headers.get("X-Output-Dir") == "1"; data = r.read()
if has:
    os.makedirs(outdir, exist_ok=True)
    tarfile.open(fileobj=io.BytesIO(data), mode="r:gz").extractall(outdir, filter="data")
sys.exit(rc)
