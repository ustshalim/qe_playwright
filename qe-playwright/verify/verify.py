"""Verification kit · Self Learning Playbook - Python Playwright (SAP SCM).  Do not edit: changes make your codes invalid.
Usage, from the qe-playwright folder (SCM Lite running, work committed):   python verify/verify.py day3"""
import csv, datetime, hashlib, importlib.util, json, os, re, subprocess, sys, urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

KIT_ID = "GAMA-PPW-K1"
ROOT = Path.cwd()
APP = os.environ.get("SCM_BASE_URL", "http://localhost:8000")
B32 = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
IGNORE = (".venv", "__pycache__", ".pytest_cache", "test-results", "reports/", "verify/results", ".gitignore")
RESULTS = ROOT / "verify" / "results"


def ensure_gitignore():
    """Browsers cannot create files whose names start with a dot, so the kit ships gitignore.txt; restore .gitignore from it."""
    root = Path.cwd()
    src, dst = root / "gitignore.txt", root / ".gitignore"
    if src.exists() and not dst.exists():
        dst.write_text(src.read_text(encoding="utf-8"), encoding="utf-8")
        print("  Created .gitignore from gitignore.txt")


def res(ok, detail="", hint=""): return (bool(ok), detail, hint)
def read(p):
    try: return (ROOT / p).read_text(encoding="utf-8")
    except Exception: return ""
def git(*a):
    try:
        r = subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True, timeout=60)
        return r.stdout.strip() if r.returncode == 0 else None
    except Exception: return None
def py_files(*folders, exclude=()):
    out = []
    for f in folders:
        base = ROOT / f
        if base.exists(): out += [p for p in base.rglob("*.py") if "__pycache__" not in p.parts and not any(str(p.relative_to(ROOT)).replace("\\", "/").startswith(e) for e in exclude)]
    return out
def grep(files, pattern): rx = re.compile(pattern); return [f for f in files if rx.search(f.read_text(encoding="utf-8", errors="ignore"))]
def code_only(text): return re.sub(r'(?m)#.*$', '', re.sub(r'"""[\s\S]*?"""', '', text))
def grep_code(files, pattern): rx = re.compile(pattern); return [f for f in files if rx.search(code_only(f.read_text(encoding="utf-8", errors="ignore")))]
def http(method, path, body=None):
    try:
        req = urllib.request.Request(APP + path, data=json.dumps(body).encode() if body is not None else None, method=method, headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=10) as r: return r.status, r.read().decode()
    except Exception as e: return -1, str(e)
def mode(**kw): return http("POST", "/api/mode", kw)
RUN_N = [0]
def pytest(*args, label="run"):
    """Run pytest; return (exit, passed, failed, skipped, output)."""
    RESULTS.mkdir(parents=True, exist_ok=True); RUN_N[0] += 1
    junit = RESULTS / f"junit-{label}-{RUN_N[0]}.xml"
    if junit.exists(): junit.unlink()
    cmd = [sys.executable, "-m", "pytest", *args, "-q", "-p", "no:cacheprovider", f"--junitxml={junit}"]
    try: r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, timeout=1500)
    except subprocess.TimeoutExpired: return (-1, 0, 0, 0, "pytest timed out")
    passed = failed = skipped = 0
    if junit.exists():
        for tc in ET.parse(junit).getroot().iter("testcase"):
            tags = {c.tag for c in tc}
            if "skipped" in tags: skipped += 1
            elif tags & {"failure", "error"}: failed += 1
            else: passed += 1
    return (r.returncode, passed, failed, skipped, (r.stdout or "") + (r.stderr or ""))
def last_line(out):
    lines = [l for l in out.strip().splitlines() if l.strip()]
    for l in reversed(lines):
        if "failed" in l or "error" in l.lower() or "FAILED" in l: return l.strip()[:160]
    return lines[-1].strip()[:160] if lines else ""
def suite_check(target, minimum, hint, *extra):
    e, p, f, s, out = pytest(target, *extra, label=re.sub(r"\W", "_", target))
    return res(e == 0 and p >= minimum and f == 0, f"{p} passed, {f} failed", hint + (f" ({last_line(out)})" if f or e not in (0,) else ""))
def load_module(rel):
    p = ROOT / rel
    if not p.exists(): return None
    spec = importlib.util.spec_from_file_location("m_" + re.sub(r"\W", "_", rel), p)
    m = importlib.util.module_from_spec(spec); sys.path.insert(0, str(p.parent)); spec.loader.exec_module(m); return m
def doc(rel, min_len=60, *words):
    t = read(rel).lower(); return len(t) >= min_len and all(w in t for w in words)
def pages_dir(): return ROOT / "capstone" / "pages"
def markers_registered():
    ini = read("capstone/pytest.ini"); m = re.search(r"markers\s*=\s*\n((?:[ \t]+.+\n?)+)", ini)
    return {l.strip().split(":")[0].strip() for l in m.group(1).splitlines() if l.strip()} if m else set()

# ---------------- checks
def c_python():
    v = sys.version_info; return res(v >= (3, 10), f"Python {v.major}.{v.minor}.{v.micro}", "Install Python 3.12 and recreate the virtual environment.")
def c_packages():
    missing = [m for m in ("playwright", "pytest", "pytest_playwright", "xdist", "pytest_html", "pytest_repeat") if importlib.util.find_spec(m) is None]
    return res(not missing, "" if not missing else "missing: " + ", ".join(missing), "Activate .venv and run: pip install -r requirements.txt")
def c_git():
    email = git("config", "user.email")
    if not email or "@" not in email: return res(False, "", 'Set your UST email: git config --global user.email "your.name@ust.com"')
    n = git("rev-list", "--count", "HEAD"); return res(n not in (None, "0"), f"{email} · {n} commit(s)", "Commit your work (git add . then git commit -m \"...\").")
def c_clean():
    s = git("status", "--porcelain")
    if s is None: return res(False, "", "This folder is not a Git repository yet. Run git init.")
    dirty = [l for l in s.splitlines() if l.strip() and not any(i in l for i in IGNORE)]
    return res(not dirty, f"{len(dirty)} uncommitted change(s)" if dirty else "", "Commit all your work: git add . then git commit -m \"...\"")
def c_app():
    st, body = http("GET", "/api/health"); return res(st == 200, "SCM Lite running" if st == 200 else "", "Start SCM Lite in another terminal: python verify/serve.py")
def c_lab1():
    try:
        m = load_module("labs/day01/po_summary.py")
        rows = [dict(r, qty=int(r["qty"])) for r in csv.DictReader(open(ROOT / "data" / "purchase_orders.csv", encoding="utf-8"))]
        out = m.summarise([dict(r) for r in rows])
        exp = {"count": len(rows), "open_qty": sum(r["qty"] for r in rows if r["status"] == "Open"), "closed": [r["po"] for r in rows if r["status"] == "Closed"]}
        ok = isinstance(out, dict) and out.get("count") == exp["count"] and out.get("open_qty") == exp["open_qty"] and sorted(out.get("closed", [])) == sorted(exp["closed"])
        return res(ok, "", "summarise(rows) must return count, open_qty and the closed PO numbers for data/purchase_orders.csv.")
    except NotImplementedError: return res(False, "not written yet", "Write summarise() in labs/day01/po_summary.py.")
    except Exception as e: return res(False, type(e).__name__, f"labs/day01/po_summary.py fails: {e}")
def c_cap1(): return res(len([l for l in read("capstone/README.md").splitlines() if l.strip()]) >= 2, "", "Create capstone/README.md (at least 2 lines) and commit it.")
def c_lab2():
    try:
        m = load_module("labs/day02/materials.py")
        if not m: return res(False, "file missing", "Create labs/day02/materials.py.")
        mats, errs = m.load_materials(str(ROOT / "data" / "materials.json"))
        ok = len(mats) == 5 and len(errs) == 1 and all(hasattr(x, "number") and hasattr(x, "stock") for x in mats)
        return res(ok, f"{len(mats)} loaded, {len(errs)} error(s)", "load_materials must return 5 materials (with number and stock) and 1 error for the bad row.")
    except Exception as e: return res(False, type(e).__name__, f"labs/day02/materials.py fails: {e}")
def c_cap2(): return res(bool(grep(py_files("capstone/utils"), r"def\s+load_materials")), "", "Add capstone/utils/data_loader.py with load_materials().")
def c_branch():
    log = git("reflog") or ""; merged = bool(re.search(r"merge\s", log)) or bool(git("log", "--merges", "--oneline", "-n", "1"))
    return res(merged, "", "Work on a branch and merge it into main (git switch -c feature/..., then git switch main; git merge feature/...).")
def c_lab(day, minimum): return lambda: suite_check(f"labs/day{day:02d}", minimum, f"Your tests in labs/day{day:02d} must pass (at least {minimum}).")
def c_cap_file(rel, minimum=1):
    def f():
        if not (ROOT / rel).exists(): return res(False, "file missing", f"Add {rel}.")
        return suite_check(rel, minimum, f"{rel} must pass.")
    return f
def c_locators():
    files = py_files("labs", "capstone", exclude=("labs/day10", "capstone/docs"))
    bad = grep_code(files, r"#__|xpath=|[\"']//")
    framed = grep_code(files, r"frame_locator\(")
    return res(not bad and framed, f"{len(bad)} file(s) with ID/XPath locators" if bad else "", "Use role, label or text locators (no #__ IDs or XPath), and frame_locator for the stock frame.")
def c_assertions(): return res(bool(grep_code(py_files("labs/day05"), r"expect\(")), "", "Use expect() assertions in labs/day05.")
def c_nosleep(*folders, exclude=()):
    def f():
        bad = grep_code(py_files(*folders, exclude=exclude), r"time\.sleep\(|wait_for_timeout\(")
        return res(not bad, ", ".join(str(b.relative_to(ROOT)) for b in bad[:3]), "Remove time.sleep and wait_for_timeout; wait for a condition with expect() instead.")
    return f
def c_fixtures(): return res("@pytest.fixture" in read("capstone/conftest.py"), "", "Add fixtures to capstone/conftest.py (for example signed_in).")
def c_markers():
    reg = markers_registered(); used = set(re.findall(r"@pytest\.mark\.(\w+)", "".join(f.read_text(encoding="utf-8") for f in py_files("capstone/tests")))) - {"parametrize", "skip", "skipif", "xfail", "usefixtures"}
    ok = bool(reg) and bool(used) and used <= reg
    return res(ok, f"used: {', '.join(sorted(used)) or 'none'}", "Register markers in capstone/pytest.ini and use them in tests (every used marker must be registered).")
def c_data():
    ok = bool(grep(py_files("capstone/tests"), r"parametrize")) and (ROOT / "capstone" / "data").exists() and any((ROOT / "capstone" / "data").iterdir())
    return res(ok, "", "Parametrise tests from files in capstone/data.")
def c_suite(minimum): return lambda: suite_check("capstone", minimum, f"The capstone suite must pass with at least {minimum} tests.")
def c_pom():
    files = list(pages_dir().glob("*.py")) if pages_dir().exists() else []
    classes = sum(len(re.findall(r"class\s+\w+.*:\s*\n\s+def __init__\(self,\s*page", f.read_text(encoding="utf-8"))) for f in files)
    leaks = grep_code(py_files("capstone/tests"), r"\.get_by_|\.locator\(|frame_locator\(")
    return res(classes >= 4 and not leaks, f"{classes} page class(es)" + (f", locators in {len(leaks)} test file(s)" if leaks else ""), "Have at least 4 page classes in capstone/pages and no locators in capstone/tests.")
def c_config():
    ok = (ROOT / "capstone/config/settings.py").exists() and "settings" in read("capstone/conftest.py") and "Welcome@123" not in code_only(read("capstone/conftest.py"))
    return res(ok, "", "Create capstone/config/settings.py, use it in conftest.py, and keep the password out of code (environment variable).")
def c_report():
    out = ROOT / "reports" / "kit-report.html"
    if out.exists(): out.unlink()
    e, p, f, s, o = pytest("capstone", f"--html={out}", "--self-contained-html", label="report")
    return res(e == 0 and out.exists() and f == 0, f"{p} passed" + (", report created" if out.exists() else ""), "pytest-html must produce a report and the suite must pass.")
def c_parallel():
    e, p, f, s, o = pytest("capstone", "-n", "2", label="parallel")
    return res(e == 0 and p > 0 and f == 0, f"{p} passed, {f} failed in parallel", "Tests must pass with pytest -n 2: make them independent of each other.")
def c_marker(m, minimum=1):
    def f():
        e, p, fl, s, o = pytest("capstone", "-m", m, label="m_" + m)
        return res(e == 0 and p >= minimum and fl == 0, f"{p} passed", f"You need at least {minimum} passing test(s) marked {m}.")
    return f
def c_incident(): return res(doc("docs/incident-day09.md", 120, "symptom", "evidence", "root cause"), "", "Write docs/incident-day09.md with Symptom, Evidence and Root cause.")
def c_catches_bug():
    if not list((ROOT / "labs/day09").glob("test_*.py")): return res(False, "no test yet", "Write labs/day09/test_po_quantity.py.")
    mode(bug=False); a = pytest("labs/day09", label="d09_normal")
    mode(bug=True); b = pytest("labs/day09", label="d09_bug"); mode(bug=False)
    ok = a[0] == 0 and a[1] > 0 and b[2] > 0
    return res(ok, f"normal: {a[1]} passed · bug mode: {b[2]} failed", "Your Day 9 test must pass normally and fail when bug mode is on.")
def c_trace():
    ev = ROOT / "capstone" / "evidence"; z = list(ev.glob("*.zip")) if ev.exists() else []
    return res(bool(z), f"{len(z)} trace(s)", "Save a trace (trace.zip) in capstone/evidence/.")
def c_flaky():
    mode(flaky=True); r = pytest("labs/day10", "--count", "3", label="d10_flaky"); mode(flaky=False)
    return res(r[0] == 0 and r[1] >= 9 and r[2] == 0, f"{r[1]} passed, {r[2]} failed in flaky mode", "All three Day 10 tests must pass 3 runs in a row in flaky mode.")
def c_mcp():
    t = read("capstone/docs/mcp-review.md").lower(); changes = len(re.findall(r"(?m)^\s*\d+[.)]\s+\S", t))
    return res("prompt" in t and changes >= 3, f"{changes} change(s) listed", "Write capstone/docs/mcp-review.md with the prompt and at least 3 numbered changes.")
def c_ai():
    files = list((ROOT / "capstone/tests").glob("test_ai_*.py")) if (ROOT / "capstone/tests").exists() else []
    if not files: return res(False, "no AI-assisted test", "Add capstone/tests/test_ai_<name>.py, reviewed and hardened.")
    return suite_check(str(files[0].relative_to(ROOT)).replace("\\", "/"), 1, "Your AI-assisted test must pass.")
def c_walkthrough(): return res(len([l for l in read("capstone/docs/walkthrough.md").splitlines() if l.strip()]) >= 4, "", "Write capstone/docs/walkthrough.md (purpose, architecture, a hard problem, what next).")
FLOWS = ("p2p", "stock", "o2c", "delivery", "dataval")
def c_flows():
    got = {m: pytest("capstone", "-m", m, label="flow_" + m) for m in FLOWS}
    missing = [m for m, r in got.items() if not (r[0] == 0 and r[1] >= 1 and r[2] == 0)]
    return res(not missing, "all 5 flows covered" if not missing else "missing or failing: " + ", ".join(missing), "Each flow needs at least one passing test with its marker: " + ", ".join(FLOWS) + ".")
def c_evidence(): return res(c_trace()[0] and doc("docs/incident-day09.md", 120), "", "Keep a trace in capstone/evidence/ and docs/incident-day09.md.")
def c_readme(): t = read("capstone/README.md").lower(); return res("pytest" in t and "pip install" in t and len(t) > 300, "", "capstone/README.md must explain how to install and run (pip install, pytest) and the structure.")
def c_submission(): return res(len([l for l in read("capstone/SUBMISSION.md").splitlines() if l.strip()]) >= 8, "", "Write capstone/SUBMISSION.md: what you built, flows, MCP review, known limitations.")

CLEAN = ("CLEAN", "All work is committed", c_clean); APPC = ("APP", "SCM Lite is running", c_app)
DAYS = {
 1: [("PYTHON", "Python 3.10 or later", c_python), ("PACKAGES", "Packages installed", c_packages), ("GIT", "Git identity and commits", c_git), CLEAN, ("LAB", "PO summary is correct", c_lab1), ("CAPSTONE", "Capstone README", c_cap1)],
 2: [CLEAN, ("LAB", "Material loader handles the bad row", c_lab2), ("CAPSTONE", "Capstone data loader", c_cap2)],
 3: [CLEAN, ("BRANCH", "Branch merged", c_branch), APPC, ("LAB", "Sign-in tests pass", c_lab(3, 2)), ("CAPSTONE", "Capstone sign-in test", c_cap_file("capstone/tests/test_signin.py"))],
 4: [CLEAN, APPC, ("LAB", "Stock lookup tests pass", c_lab(4, 3)), ("LOCATORS", "Resilient locators only", c_locators), ("CAPSTONE", "Capstone stock test", c_cap_file("capstone/tests/test_stock.py"))],
 5: [CLEAN, APPC, ("LAB", "Purchase-order tests pass", c_lab(5, 2)), ("ASSERTIONS", "Web-first assertions", c_assertions), ("NOSLEEP", "No fixed sleeps", c_nosleep("capstone", "labs/day05", exclude=("capstone/docs",))), ("CAPSTONE", "Capstone PO test", c_cap_file("capstone/tests/test_purchase_order.py"))],
 6: [CLEAN, APPC, ("FIXTURES", "Fixtures in conftest.py", c_fixtures), ("MARKERS", "Markers registered and used", c_markers), ("DATA", "Data-driven tests", c_data), ("SUITE", "Capstone suite (6+ tests)", c_suite(6))],
 7: [CLEAN, APPC, ("POM", "Page Object Model", c_pom), ("SUITE", "Capstone suite (6+ tests)", c_suite(6))],
 8: [CLEAN, APPC, ("CONFIG", "Configuration, no password in code", c_config), ("REPORT", "HTML report", c_report), ("PARALLEL", "Runs in parallel", c_parallel), ("O2C", "Order-to-cash test", c_marker("o2c"))],
 9: [CLEAN, APPC, ("INCIDENT", "Incident note", c_incident), ("CATCHES-BUG", "Your test catches the defect", c_catches_bug), ("TRACE", "Trace saved as evidence", c_trace)],
 10: [CLEAN, APPC, ("FLAKY", "Stable in flaky mode", c_flaky), ("NOSLEEP", "No fixed sleeps", c_nosleep("capstone", "labs/day10", exclude=("capstone/docs",))), ("DELIVERY", "Delivery test", c_marker("delivery"))],
 11: [CLEAN, APPC, ("MCP-REVIEW", "MCP review written", c_mcp), ("AI-TEST", "AI-assisted test passes", c_ai)],
 12: [CLEAN, APPC, ("E2E", "End-to-end chains", c_marker("e2e", 2)), ("DATAVAL", "Data-validation test", c_marker("dataval")), ("PARALLEL", "Runs in parallel", c_parallel)],
 13: [CLEAN, APPC, ("WALKTHROUGH", "Walkthrough written", c_walkthrough), ("SUITE", "Capstone suite (10+ tests)", c_suite(10))],
 14: [CLEAN, APPC, ("FLOWS", "All five SCM flows", c_flows), ("SUITE", "Capstone suite (15+ tests)", c_suite(15)), ("REPORT", "HTML report", c_report), ("EVIDENCE", "Debugging evidence kept", c_evidence)],
 15: [CLEAN, APPC, ("SUITE", "Capstone suite (15+ tests)", c_suite(15)), ("FLOWS", "All five SCM flows", c_flows), ("README", "README complete", c_readme), ("SUBMISSION", "SUBMISSION.md written", c_submission), ("PARALLEL", "Runs in parallel", c_parallel)]}
TITLES = ["", "Setup, Python basics and your first commit", "Functions, modules, classes, files and exceptions", "Git workflow and your first Playwright script", "Locators that survive SAP Fiori screens", "Actions, auto-waiting and assertions", "pytest: fixtures, parametrisation and markers", "The Page Object Model", "Configuration, test data, reports and parallel runs", "Debugging: Trace Viewer, Inspector, video and logs", "Maintenance: flaky tests, resilient locators and refactoring", "Playwright MCP with Claude Desktop", "End-to-end SAP SCM flows and data validation", "Interview readiness and capstone review", "Capstone day 1", "Capstone day 2"]

def completion_code(day, email, commit, ids):
    dd = f"{day:02d}"; ch = hashlib.sha256(",".join(sorted(ids)).encode()).hexdigest()
    h = hashlib.sha256(f"{KIT_ID}|{email.strip().lower()}|{dd}|{commit}|{ch}".encode()).hexdigest()
    s = "".join(B32[int(h[i * 2:i * 2 + 2], 16) % 32] for i in range(8))
    return f"D{dd}-{commit.upper()}-{s[:4]}-{s[4:]}"

def main():
    try: sys.stdout.reconfigure(encoding="utf-8")
    except Exception: pass
    m = re.fullmatch(r"day0?(\d{1,2})", (sys.argv[1] if len(sys.argv) > 1 else "").lower())
    day = int(m.group(1)) if m else 0
    ensure_gitignore()
    if day not in DAYS: print("Usage: python verify/verify.py day1   (days 1 to 15)"); sys.exit(2)
    if not (ROOT / "verify" / "verify.py").exists(): print("Run this from the qe-playwright folder (the one that contains verify/)."); sys.exit(2)
    print(f"\nDay {day} verification · {TITLES[day]}\n{KIT_ID} · {datetime.datetime.now():%d %b %Y %H:%M}\n")
    results, all_ok = [], True
    for key, label, fn in DAYS[day]:
        try: ok, detail, hint = fn()
        except Exception as e: ok, detail, hint = False, "", f"Check could not run: {e}"
        all_ok &= ok; results.append({"id": f"D{day:02d}-{key}", "pass": ok, "detail": detail})
        print(f"  {'✔' if ok else '✘'} {label}" + (f"  ({detail})" if detail else ""))
        if not ok and hint: print(f"      → {hint}")
    email = git("config", "user.email") or ""; commit = git("rev-parse", "--short=8", "HEAD") or ""
    print(f"\n  {sum(r['pass'] for r in results)} of {len(results)} checks passed.")
    code = None
    if all_ok:
        code = completion_code(day, email, commit, [r["id"] for r in results])
        print(f"\n  Day {day} verified. Enter this completion code on the Unlock screen:\n\n      {code}\n\n  Learner: {email} · Commit: {commit}")
    else: print("\n  Fix the items marked ✘ and run the verification again.")
    RESULTS.mkdir(parents=True, exist_ok=True)
    f = RESULTS / f"day{day:02d}-{datetime.datetime.now():%Y%m%d-%H%M%S}.json"
    f.write_text(json.dumps({"kit": KIT_ID, "day": day, "learner": email, "commit": commit, "time": datetime.datetime.now().isoformat(), "pass": all_ok, "code": code, "results": results}, indent=2), encoding="utf-8")
    print(f"  Evidence saved: {f.relative_to(ROOT)}\n"); sys.exit(0 if all_ok else 1)

if __name__ == "__main__": main()
