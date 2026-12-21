import json, sys, time, urllib.request

op = urllib.request.build_opener(urllib.request.ProxyHandler({}))
deadline = time.time() + float(sys.argv[1]) if len(sys.argv) > 1 else time.time() + 240
while time.time() < deadline:
    try:
        j = json.loads(op.open("http://127.0.0.1:8051/health", timeout=3).read())
        if j.get("loaded"):
            print("loaded max_context=%s model=%s" % (j.get("max_context"), j.get("model")))
            sys.exit(0)
    except Exception:
        pass
    time.sleep(2)
print("NOT loaded in time")
sys.exit(1)
