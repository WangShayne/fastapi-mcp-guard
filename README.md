# fastapi-mcp-guard · FastAPI → MCP 暴露风险扫描器

把 FastAPI 应用一键转成 MCP 工具很方便，但默认把所有路由都暴露给 Agent、无鉴权，等于把删除、退款、管理接口递到模型手里。本工具静态扫描你的 FastAPI 源码，给每个路由打 MCP 暴露风险分，生成报告和默认拒绝的白名单配置。

## 用法

```bash
python3 mcp_guard.py 你的app目录 --out report/
python3 mcp_guard.py 你的app目录 --fail-on HIGH   # CI 里有高危就失败
```

零依赖，Python 3.10+。只读扫描，不修改源码，不联网。

## 样例结果（sample/app.py，6 个路由）

- CRITICAL 2：`DELETE /admin/users/{user_id}`、`POST /payments/refund` —— 禁止暴露
- MEDIUM 1：`POST /orders` —— 鉴权+白名单后才暴露
- LOW 3：健康检查、商品列表、带 Depends 的管理统计

完整报告见 `sample_output/mcp-risk-report.md`，白名单见 `sample_output/mcp-whitelist.json`。

## 评分规则

方法基础分（DELETE 8 / PUT·PATCH 6 / POST 4 / GET 1）+ 危险词（delete/admin/payment/secret/shell 等）− 鉴权依赖提示。≥12 CRITICAL，≥8 HIGH，≥4 MEDIUM。

## 诚实边界

静态启发式扫描：动态注册的路由、include_router 的前缀拼接、运行时中间件鉴权都看不到；Depends 可能是分页而非鉴权。不能替代人工审查与渗透测试。上线前务必用无 token 请求复测 MCP 入口。

---

# fastapi-mcp-guard · MCP Exposure Risk Scanner for FastAPI

Turning a FastAPI app into MCP tools in one step is convenient, but by default every route is exposed to the agent with no authentication — handing delete, refund, and admin endpoints straight to the model. This tool statically scans your FastAPI source, scores each route's MCP exposure risk, and generates a report plus a default-deny allowlist config.

## Usage

```bash
python3 mcp_guard.py path/to/your/app --out report/
python3 mcp_guard.py path/to/your/app --fail-on HIGH   # fail CI when high-risk routes exist
```

Zero dependencies, Python 3.10+. Read-only scan; never modifies source; no network access.

## Sample result (sample/app.py, 6 routes)

- CRITICAL ×2: `DELETE /admin/users/{user_id}`, `POST /payments/refund` — do not expose
- MEDIUM ×1: `POST /orders` — expose only with auth + allowlist
- LOW ×3: health check, product list, admin stats behind Depends

Full report: `sample_output/mcp-risk-report.md`; allowlist: `sample_output/mcp-whitelist.json`.

## Scoring rules

Method base score (DELETE 8 / PUT·PATCH 6 / POST 4 / GET 1) + dangerous keywords (delete/admin/payment/secret/shell, etc.) − auth-dependency hints. ≥12 CRITICAL, ≥8 HIGH, ≥4 MEDIUM.

## Honest limitations

Static heuristic scan: dynamically registered routes, `include_router` prefix composition, and runtime middleware auth are invisible; a `Depends` may be pagination rather than auth. This does not replace manual review or penetration testing. Before going live, re-test the MCP endpoint with token-less requests.
