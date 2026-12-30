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

## 改造清单

1. MCP 层默认 deny，只白名单放行 LOW 只读端点。
2. HIGH/CRITICAL 端点禁止暴露；确需暴露先加鉴权依赖、审计日志与二次确认。
3. 给 MCP 入口加独立 token，不要复用用户登录态裸奔。
4. 写操作工具加参数上限与幂等键，防 Agent 误调用批量执行。
5. 上线前用无 token 请求复测：应全部 401/403。

> 本工具是静态启发式扫描，不能替代人工审查与渗透测试；鉴权检测可能误报/漏报。
