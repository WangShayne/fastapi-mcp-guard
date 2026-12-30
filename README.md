# FastAPI → MCP 安全改造包（fastapi-mcp-guard）

日更三作 ThreeADay Day 3（2026-12-30）项目 1。晨报题：FastAPI 转 MCP 安全改造包（app.mcp 默认无鉴权）。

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
完整报告见 sample_output/mcp-risk-report.md，白名单见 sample_output/mcp-whitelist.json。

## 评分规则
方法基础分（DELETE 8 / PUT·PATCH 6 / POST 4 / GET 1）+ 危险词（delete/admin/payment/secret/shell 等）− 鉴权依赖提示。≥12 CRITICAL，≥8 HIGH，≥4 MEDIUM。

## 诚实边界
静态启发式扫描：动态注册的路由、include_router 的前缀拼接、运行时中间件鉴权都看不到；Depends 可能是分页而非鉴权。不能替代人工审查与渗透测试。上线前务必用无 token 请求复测 MCP 入口。
