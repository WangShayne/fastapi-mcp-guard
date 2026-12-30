# fastapi-mcp-guard · FastAPI → MCP 暴露风险扫描器

[English](README.md) | 简体中文

**把 FastAPI 一键转成 MCP 工具之前，先扫一遍：哪些路由能暴露给 Agent、哪些绝对不能——给每个路由打风险分，生成报告和默认拒绝的白名单。给正在把内部 API 接给 AI Agent 的后端团队用。**

![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-blue) ![零依赖 Zero dependencies](https://img.shields.io/badge/dependencies-0-green) ![只读扫描 Read-only](https://img.shields.io/badge/scan-read--only-lightgrey) ![测试 Tests](https://img.shields.io/badge/tests-4%20passed-brightgreen)

![概览图 Overview](docs/overview.png)

## 它干什么

一键转换工具默认把**所有**路由都暴露给 Agent、且常常无鉴权，等于把删除、退款、管理接口递到模型手里。本工具在暴露之前做一次静态体检：

- **静态扫描** FastAPI 源码里的路由装饰器（AST 解析），只读、不改源码、不联网、零依赖。
- **逐路由打分**：方法基础分 + 路径/函数名危险词 − 鉴权依赖（`Depends`）提示，分 CRITICAL / HIGH / MEDIUM / LOW 四级。
- **生成两份产物**：Markdown 风险报告（每条路由的分数、鉴权提示、建议 + 改造清单）和默认拒绝（`default: deny`）的白名单 JSON，可直接照着配 MCP 层。
- **可进 CI**：`--fail-on HIGH` 时只要有 HIGH 及以上路由就以非零码退出，拦住危险暴露合入。

> **具体场景**：你准备把订单系统的 FastAPI 应用转成 MCP 工具让 Agent 查单。先跑一遍扫描，报告指出 `POST /payments/refund`（21 分，CRITICAL）和 `DELETE /admin/users/{user_id}`（23 分，CRITICAL）都没有鉴权提示——如果直接一键转换，Agent（或提示注入）就能调退款和删用户。你于是只把健康检查、商品列表等 LOW 只读端点放进白名单，其余默认拒绝。

## 工作流程

```mermaid
flowchart LR
    A["FastAPI 源码<br/>文件或目录"] --> B["静态扫描<br/>AST 解析路由装饰器"]
    B --> C["风险评分<br/>方法分 + 危险词 − 鉴权提示"]
    C --> D["分级<br/>CRITICAL / HIGH / MEDIUM / LOW"]
    D --> E["mcp-risk-report.md<br/>风险报告 + 改造清单"]
    D --> F["mcp-whitelist.json<br/>default: deny 白名单"]
```

## 真实样例输出

对自带样例 `sample/app.py`（6 个路由）实跑，报告 `sample_output/mcp-risk-report.md` 原文摘录：

```markdown
# FastAPI → MCP 暴露风险报告

共扫描到 6 个路由：CRITICAL 2 / HIGH 0 / MEDIUM 1 / LOW 3

| 等级 | 分数 | 方法 | 路径 | 处理函数 | 鉴权提示 | 建议 |
|---|---|---|---|---|---|---|
| CRITICAL | 23 | DELETE | `/admin/users/{user_id}` | delete_user | 无 | 禁止暴露到 MCP |
| CRITICAL | 21 | POST | `/payments/refund` | refund_payment | 无 | 禁止暴露到 MCP |
| MEDIUM | 4 | POST | `/orders` | create_order | 无 | 仅在鉴权+白名单后暴露 |
| LOW | 2 | GET | `/admin/stats` | admin_stats | 有 | 可暴露，仍建议只读白名单 |
| LOW | 1 | GET | `/health` | health | 无 | 可暴露，仍建议只读白名单 |
| LOW | 1 | GET | `/products` | list_products | 无 | 可暴露，仍建议只读白名单 |
```

配套白名单 `sample_output/mcp-whitelist.json` 原文摘录：

```json
{
  "mcp": {
    "default": "deny",
    "require_auth": true,
    "allow_readonly": ["GET /admin/stats", "GET /health", "GET /products"],
    "explicit_deny": ["DELETE /admin/users/{user_id}", "POST /payments/refund"]
  }
}
```

## 快速开始

零依赖，Python 3.10+，克隆后直接跑：

```bash
# 扫描自带样例，把报告和白名单写到 report/
python3 mcp_guard.py sample --out report/

# 扫描你自己的应用（文件或目录均可；不加 --out 则报告打印到终端）
python3 mcp_guard.py path/to/your/app --out report/

# CI 门禁：有 HIGH 及以上路由就失败（退出码非零）
python3 mcp_guard.py path/to/your/app --fail-on HIGH
```

## 评分规则

| 因素 | 规则 |
|---|---|
| 方法基础分 | DELETE 8 / PUT·PATCH 6 / POST 4 / GET·HEAD·OPTIONS 1 |
| 危险词（路径+函数名命中即加） | `shell`/`exec` +8，`command` +7，`delete`/`refund`/`payment`/`secret`/`password` 等 +6，`admin`/`token`/`permission` +5，`upload`/`config`/`role` +4，`user(s)` +2（完整词表见 `mcp_guard.py` 的 `DANGER_WORDS`） |
| 鉴权提示 | 装饰器或函数签名里检测到 `Depends(...)` 则 −4（下限 0） |
| 分级 | ≥12 CRITICAL / ≥8 HIGH / ≥4 MEDIUM / <4 LOW |

## 输出说明

| 产物 | 内容 | 怎么用 |
|---|---|---|
| `mcp-risk-report.md` | 路由总数与分级计数、逐路由分数/鉴权提示/建议表、5 条改造清单 | 人工审查，逐条决定暴露与否 |
| `mcp-whitelist.json` | `default: deny`、`require_auth: true`、LOW 只读端点进 `allow_readonly`、HIGH/CRITICAL 进 `explicit_deny` | 照此配置 MCP 层；MEDIUM 端点逐个人工确认后再加入，不要用通配符放行写操作 |
| 退出码 | `--fail-on CRITICAL/HIGH/MEDIUM` 命中对应等级及以上时非零退出 | 接 CI 门禁 |

## 文件结构

```
fastapi-mcp-guard/
├── mcp_guard.py            # 扫描器本体（单文件，零依赖）
├── sample/app.py           # 样例应用（6 个路由）
├── sample_output/
│   ├── mcp-risk-report.md  # 样例报告
│   └── mcp-whitelist.json  # 样例白名单
├── docs/overview.png       # 本页概览图
└── tests/test_mcp_guard.py # 4 个测试
```

## 测试

4 个测试覆盖：路由发现、危险路由判 CRITICAL/HIGH、白名单拒绝危险端点、报告计数。全部通过：

```bash
python3 -m pytest tests -q   # 4 passed
```

## 诚实边界

静态启发式扫描：动态注册的路由、include_router 的前缀拼接、运行时中间件鉴权都看不到；Depends 可能是分页而非鉴权。不能替代人工审查与渗透测试。上线前务必用无 token 请求复测 MCP 入口。
