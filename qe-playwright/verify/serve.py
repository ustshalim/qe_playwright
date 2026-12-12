"""SCM Lite practice app for the Python Playwright (SAP SCM) playbook.
Run from the qe-playwright folder:   python verify/serve.py      (then open http://localhost:8000)
Data lives in memory and resets when you restart the server. Training modes: POST /api/mode {"bug": true, "flaky": true}."""
import csv, io, json, random, re, sys, threading, time
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
from urllib.parse import urlparse, parse_qs

APP = Path(__file__).with_name("app")
PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8000
LOCK = threading.Lock()
S = {}

def ensure_gitignore():
    """Browsers cannot create files whose names start with a dot, so the kit ships gitignore.txt; restore .gitignore from it."""
    root = Path.cwd()
    src, dst = root / "gitignore.txt", root / ".gitignore"
    if src.exists() and not dst.exists():
        dst.write_text(src.read_text(encoding="utf-8"), encoding="utf-8")
        print("Created .gitignore from gitignore.txt")


def reset():
    S.clear()
    S["mode"] = {"bug": False, "flaky": False}
    S["materials"] = {m[0]: {"number": m[0], "description": m[1]} for m in [
        ("MAT-1001", "Hex bolt M8"), ("MAT-1002", "Pallet wrap"), ("MAT-1003", "Bearing 6204"),
        ("MAT-1004", "Gear oil 5 L"), ("MAT-1005", "Safety gloves")]}
    S["stock"] = {("MAT-1001", "1000"): [120, 10], ("MAT-1002", "1000"): [0, 0], ("MAT-1003", "1000"): [45, 5],
                  ("MAT-1004", "1000"): [300, 20], ("MAT-1005", "1000"): [75, 0],
                  ("MAT-1001", "2000"): [60, 0], ("MAT-1003", "2000"): [15, 0], ("MAT-1004", "2000"): [80, 10]}
    S["pos"] = [dict(po=p, vendor=v, material=m, qty=q, plant="1000", status=s) for p, v, m, q, s in [
        ("4500000101", "V-200", "MAT-1001", 20, "Open"), ("4500000102", "V-210", "MAT-1002", 5, "Closed"),
        ("4500000103", "V-200", "MAT-1003", 40, "Open"), ("4500000104", "V-305", "MAT-1004", 12, "Open"),
        ("4500000105", "V-210", "MAT-1005", 150, "Received"), ("4500000106", "V-305", "MAT-1001", 8, "Closed")]]
    S["next_po"] = 4500000201
    S["sos"] = [dict(so=s, customer=c, material=m, qty=q, plant="1000", confirmed=0, status="Open") for s, c, m, q in [
        ("1000231", "C-501", "MAT-1001", 20), ("1000232", "C-502", "MAT-1003", 50), ("1000233", "C-503", "MAT-1004", 10)]]
    S["next_so"] = 1000301
    S["dels"] = [dict(delivery="80000123", so="1000201", material="MAT-1004", qty=6, status="In transit")]
    S["next_del"] = 80000301
reset()

def atp(material, plant):
    u, r = S["stock"].get((material, plant), [0, 0]); return max(u - r, 0)

class H(SimpleHTTPRequestHandler):
    def __init__(self, *a, **k): super().__init__(*a, directory=str(APP), **k)
    def log_message(self, *a): pass
    def end_headers(self):
        self.send_header("Cache-Control", "no-store"); super().end_headers()
    def send_json(self, code, obj):
        b = json.dumps(obj).encode()
        self.send_response(code); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def body(self):
        n = int(self.headers.get("Content-Length") or 0)
        try: return json.loads(self.rfile.read(n) or b"{}")
        except Exception: return {}
    def delay(self):
        if S["mode"]["flaky"]: time.sleep(random.uniform(0.3, 2.2))
        else: time.sleep(0.15)
    def do_GET(self):
        u = urlparse(self.path); q = parse_qs(u.query); p = u.path
        if not p.startswith("/api/"): return super().do_GET()
        if p == "/api/health": return self.send_json(200, {"status": "UP", "mode": S["mode"]})
        self.delay()
        with LOCK:
            if p == "/api/mode": return self.send_json(200, S["mode"])
            if p == "/api/stock":
                plant = (q.get("plant") or ["1000"])[0]; mat = (q.get("material") or [""])[0].strip().upper()
                rows = [dict(material=m, description=S["materials"][m]["description"], plant=pl, unrestricted=v[0], reserved=v[1], atp=atp(m, pl))
                        for (m, pl), v in sorted(S["stock"].items()) if pl == plant and (not mat or m == mat)]
                return self.send_json(200, rows)
            if p == "/api/pos": return self.send_json(200, S["pos"])
            if p == "/api/salesorders": return self.send_json(200, S["sos"])
            m = re.fullmatch(r"/api/salesorders/(\d+)", p)
            if m:
                so = next((x for x in S["sos"] if x["so"] == m.group(1)), None)
                return self.send_json(200, so) if so else self.send_json(404, {"error": "Sales order not found"})
            if p == "/api/deliveries":
                no = (q.get("no") or [""])[0].strip()
                rows = [d for d in S["dels"] if not no or d["delivery"] == no]
                return self.send_json(200, rows)
            if p == "/api/export/pos.csv":
                rows = S["pos"][:-1] if S["mode"]["bug"] else S["pos"]
                out = io.StringIO(); w = csv.writer(out); w.writerow(["po", "vendor", "material", "qty", "plant", "status"])
                for r in rows: w.writerow([r["po"], r["vendor"], r["material"], r["qty"], r["plant"], r["status"]])
                b = out.getvalue().encode()
                self.send_response(200); self.send_header("Content-Type", "text/csv"); self.send_header("Content-Disposition", 'attachment; filename="purchase_orders_export.csv"')
                self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b); return
        self.send_json(404, {"error": "Not found"})
    def do_POST(self):
        p = urlparse(self.path).path; b = self.body()
        if p == "/api/mode":
            with LOCK:
                for k in ("bug", "flaky"):
                    if k in b: S["mode"][k] = bool(b[k])
            return self.send_json(200, S["mode"])
        if p == "/api/reset":
            with LOCK: reset()
            return self.send_json(200, {"status": "reset"})
        self.delay()
        with LOCK:
            if p == "/api/login":
                ok = b.get("user") == "qe.learner" and b.get("password") == "Welcome@123"
                return self.send_json(200 if ok else 401, {"ok": ok})
            if p == "/api/pos":
                try: qty = int(b.get("qty"))
                except Exception: return self.send_json(400, {"error": "Enter a quantity greater than 0"})
                if qty <= 0: return self.send_json(400, {"error": "Enter a quantity greater than 0"})
                mat = str(b.get("material", "")).strip().upper()
                if mat not in S["materials"]: return self.send_json(400, {"error": "Material " + mat + " does not exist"})
                if S["mode"]["bug"] and qty > 99: qty -= 1           # training defect for the Day 9 incident lab
                po = str(S["next_po"]); S["next_po"] += 1
                row = dict(po=po, vendor=str(b.get("vendor", "")).strip(), material=mat, qty=qty, plant=str(b.get("plant", "1000")), status="Open")
                S["pos"].append(row); return self.send_json(201, row)
            m = re.fullmatch(r"/api/pos/(\d+)/gr", p)
            if m:
                row = next((x for x in S["pos"] if x["po"] == m.group(1)), None)
                if not row: return self.send_json(404, {"error": "Purchase order not found"})
                if row["status"] != "Open": return self.send_json(409, {"error": "Goods receipt not possible for status " + row["status"]})
                st = S["stock"].setdefault((row["material"], row["plant"]), [0, 0]); st[0] += row["qty"]; row["status"] = "Received"
                return self.send_json(200, row)
            if p == "/api/salesorders":
                try: qty = int(b.get("qty"))
                except Exception: qty = 0
                mat = str(b.get("material", "")).strip().upper()
                if qty <= 0 or mat not in S["materials"] or not str(b.get("customer", "")).strip():
                    return self.send_json(400, {"error": "Enter customer, an existing material and a quantity greater than 0"})
                so = str(S["next_so"]); S["next_so"] += 1
                row = dict(so=so, customer=str(b["customer"]).strip(), material=mat, qty=qty, plant="1000", confirmed=0, status="Open")
                S["sos"].append(row); return self.send_json(201, row)
            m = re.fullmatch(r"/api/salesorders/(\d+)/(atp|delivery)", p)
            if m:
                so = next((x for x in S["sos"] if x["so"] == m.group(1)), None)
                if not so: return self.send_json(404, {"error": "Sales order not found"})
                if m.group(2) == "atp":
                    so["confirmed"] = min(so["qty"], atp(so["material"], so["plant"]))
                    so["status"] = "Confirmed" if so["confirmed"] == so["qty"] else ("Partially confirmed" if so["confirmed"] else "Not confirmed")
                    return self.send_json(200, so)
                if so["status"] == "Delivered": return self.send_json(409, {"error": "Sales order already delivered"})
                if so["confirmed"] <= 0: return self.send_json(409, {"error": "Run the availability check first"})
                st = S["stock"][(so["material"], so["plant"])]; st[0] -= so["confirmed"]
                d = dict(delivery=str(S["next_del"]), so=so["so"], material=so["material"], qty=so["confirmed"], status="Goods issue posted")
                S["next_del"] += 1; S["dels"].append(d); so["status"] = "Delivered"
                return self.send_json(201, d)
        self.send_json(404, {"error": "Not found"})

if __name__ == "__main__":
    ensure_gitignore()
    srv = ThreadingHTTPServer(("localhost", PORT), H)
    print(f"SCM Lite running on http://localhost:{PORT}   (Ctrl+C to stop)")
    try: srv.serve_forever()
    except KeyboardInterrupt: pass
