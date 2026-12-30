import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from mcp_guard import scan_source, whitelist_config, render_report

SRC = '''
from fastapi import FastAPI, Depends
app = FastAPI()

@app.get("/health")
def health(): return {}

@app.delete("/admin/users/{id}")
def delete_user(id: int): return {}

@app.post("/payments/refund")
def refund(): return {}
'''


def test_scan_finds_routes():
    routes = scan_source(SRC)
    assert len(routes) == 3


def test_delete_admin_is_critical_or_high():
    routes = {r["path"]: r for r in scan_source(SRC)}
    assert routes["/admin/users/{id}"]["level"] in ("HIGH", "CRITICAL")
    assert routes["/health"]["level"] == "LOW"


def test_whitelist_denies_dangerous():
    cfg = whitelist_config(scan_source(SRC))["mcp"]
    assert "GET /health" in cfg["allow_readonly"]
    assert any("DELETE" in d for d in cfg["explicit_deny"])
    assert cfg["default"] == "deny"


def test_report_mentions_counts():
    report = render_report(scan_source(SRC), [])
    assert "共扫描到 3 个路由" in report
