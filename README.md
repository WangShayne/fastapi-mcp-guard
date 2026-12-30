# fastapi-mcp-guard · MCP Exposure Risk Scanner for FastAPI

English | [简体中文](README.zh-CN.md)

**Before you turn a FastAPI app into MCP tools in one step, scan it first: score every route's exposure risk and get a report plus a default-deny allowlist — so you know what an agent may call and what it must never touch. Built for backend teams wiring internal APIs to AI agents.**

![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-blue) ![Zero dependencies](https://img.shields.io/badge/dependencies-0-green) ![Read-only](https://img.shields.io/badge/scan-read--only-lightgrey) ![Tests](https://img.shields.io/badge/tests-4%20passed-brightgreen)

![Overview](docs/overview.png)

## What it does

One-step converters expose **every** route to the agent by default, often with no authentication — handing delete, refund, and admin endpoints straight to the model. This tool is the pre-flight check:

- **Statically scans** route decorators in your FastAPI source (AST parsing). Read-only, never modifies source, no network, zero dependencies.
- **Scores each route**: method base score + dangerous keywords in path/handler name − auth-dependency (`Depends`) hint, graded CRITICAL / HIGH / MEDIUM / LOW.
- **Produces two artifacts**: a Markdown risk report (per-route score, auth hint, recommendation, plus a remediation checklist) and a default-deny (`default: deny`) allowlist JSON you can apply to your MCP layer.
- **CI-ready**: with `--fail-on HIGH`, the process exits non-zero when HIGH-or-worse routes exist, blocking dangerous exposure from merging.

> **Scenario**: you are about to convert your order system's FastAPI app into MCP tools so an agent can look up orders. You scan first, and the report flags `POST /payments/refund` (21 pts, CRITICAL) and `DELETE /admin/users/{user_id}` (23 pts, CRITICAL), neither with an auth hint — a one-step conversion would let the agent (or a prompt injection) issue refunds and delete users. So you allowlist only the LOW read-only endpoints (health check, product list) and deny everything else by default.

## How it works

```mermaid
flowchart LR
    A["FastAPI source<br/>file or directory"] --> B["Static scan<br/>AST route decorators"]
    B --> C["Risk scoring<br/>method + keywords − auth hint"]
    C --> D["Grading<br/>CRITICAL / HIGH / MEDIUM / LOW"]
    D --> E["mcp-risk-report.md<br/>report + checklist"]
    D --> F["mcp-whitelist.json<br/>default: deny allowlist"]
```

## Real sample output

Running it on the bundled `sample/app.py` (6 routes) produces `sample_output/mcp-risk-report.md`; excerpt (report text is in Chinese):

```markdown
共扫描到 6 个路由：CRITICAL 2 / HIGH 0 / MEDIUM 1 / LOW 3

| CRITICAL | 23 | DELETE | `/admin/users/{user_id}` | delete_user | 无 | 禁止暴露到 MCP |
| CRITICAL | 21 | POST | `/payments/refund` | refund_payment | 无 | 禁止暴露到 MCP |
| MEDIUM | 4 | POST | `/orders` | create_order | 无 | 仅在鉴权+白名单后暴露 |
| LOW | 2 | GET | `/admin/stats` | admin_stats | 有 | 可暴露，仍建议只读白名单 |
| LOW | 1 | GET | `/health` | health | 无 | 可暴露，仍建议只读白名单 |
| LOW | 1 | GET | `/products` | list_products | 无 | 可暴露，仍建议只读白名单 |
```

In short: 2 CRITICAL (do not expose), 1 MEDIUM (auth + allowlist only), 3 LOW (exposable, read-only allowlist still advised). The companion `sample_output/mcp-whitelist.json` sets `"default": "deny"`, `"require_auth": true`, puts the three LOW GET routes in `allow_readonly`, and the two CRITICAL routes in `explicit_deny`.

## Quick start

Zero dependencies, Python 3.10+. Clone and run:

```bash
# Scan the bundled sample; write report + allowlist to report/
python3 mcp_guard.py sample --out report/

# Scan your own app (file or directory; without --out the report prints to stdout)
python3 mcp_guard.py path/to/your/app --out report/

# CI gate: fail (non-zero exit) if HIGH-or-worse routes exist
python3 mcp_guard.py path/to/your/app --fail-on HIGH
```

## Scoring rules

| Factor | Rule |
|---|---|
| Method base score | DELETE 8 / PUT·PATCH 6 / POST 4 / GET·HEAD·OPTIONS 1 |
| Dangerous keywords (path + handler name) | `shell`/`exec` +8, `command` +7, `delete`/`refund`/`payment`/`secret`/`password` etc. +6, `admin`/`token`/`permission` +5, `upload`/`config`/`role` +4, `user(s)` +2 (full table: `DANGER_WORDS` in `mcp_guard.py`) |
| Auth hint | `Depends(...)` in the decorator or signature: −4 (floor 0) |
| Grades | ≥12 CRITICAL / ≥8 HIGH / ≥4 MEDIUM / <4 LOW |

## Outputs

| Artifact | Contents | How to use it |
|---|---|---|
| `mcp-risk-report.md` | Route counts by grade, per-route score/auth-hint/recommendation table, 5-item remediation checklist | Manual review; decide exposure route by route |
| `mcp-whitelist.json` | `default: deny`, `require_auth: true`, LOW read-only routes in `allow_readonly`, HIGH/CRITICAL in `explicit_deny` | Apply to your MCP layer; add MEDIUM routes only after individual review, never wildcard-allow writes |
| Exit code | Non-zero when `--fail-on CRITICAL/HIGH/MEDIUM` matches | CI gate |

## Project layout

```
fastapi-mcp-guard/
├── mcp_guard.py            # the scanner (single file, zero dependencies)
├── sample/app.py           # sample app (6 routes)
├── sample_output/
│   ├── mcp-risk-report.md  # sample report
│   └── mcp-whitelist.json  # sample allowlist
├── docs/overview.png       # overview image above
└── tests/test_mcp_guard.py # 4 tests
```

## Tests

4 tests cover route discovery, dangerous-route grading, allowlist denial, and report counts. All pass:

```bash
python3 -m pytest tests -q   # 4 passed
```

## Honest limitations

Static heuristic scan: dynamically registered routes, `include_router` prefix composition, and runtime middleware auth are invisible; a `Depends` may be pagination rather than auth. This does not replace manual review or penetration testing. Before going live, re-test the MCP endpoint with token-less requests.
