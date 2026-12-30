#!/usr/bin/env python3
"""FastAPI -> MCP 安全改造扫描器。

扫描 FastAPI 源码中的路由装饰器，评估每个端点若被 MCP 暴露的风险，
生成 Markdown 报告与白名单配置建议。只读扫描，不修改源码，不联网。
"""
import argparse, ast, json, re, sys
from pathlib import Path

METHOD_RISK = {"GET": 1, "HEAD": 1, "OPTIONS": 1, "POST": 4, "PUT": 6, "PATCH": 6, "DELETE": 8}
DANGER_WORDS = {
    "delete": 6, "remove": 6, "drop": 6, "purge": 6, "admin": 5, "root": 5,
    "payment": 6, "pay": 5, "charge": 6, "refund": 6, "transfer": 6,
    "secret": 6, "token": 5, "password": 6, "credential": 6, "key": 4,
    "shell": 8, "exec": 8, "command": 7, "upload": 4, "config": 4,
    "user": 2, "users": 2, "role": 4, "permission": 5, "grant": 5,
}
AUTH_HINTS = ("auth", "login", "permission", "require_", "verify", "oauth", "jwt", "token")
ROUTE_METHODS = {"get", "post", "put", "patch", "delete", "head", "options"}


def score_route(method, path, func_name, has_auth):
    score = METHOD_RISK.get(method, 3)
    reasons = [f"方法 {method} 基础分 {score}"]
    text = f"{path} {func_name}".lower()
    for word, pts in DANGER_WORDS.items():
        if re.search(rf"(?<![a-z]){word}(?![a-z])|{word}_|_{word}", text):
            score += pts
            reasons.append(f"命中危险词 {word} +{pts}")
    if has_auth:
        score = max(0, score - 4)
        reasons.append("检测到鉴权依赖 -4")
    else:
        reasons.append("未检测到鉴权依赖")
    level = "CRITICAL" if score >= 12 else "HIGH" if score >= 8 else "MEDIUM" if score >= 4 else "LOW"
    return score, level, reasons


def scan_source(source, filename="<memory>"):
    tree = ast.parse(source, filename=filename)
    routes = []
    for node in ast.walk(tree):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        for dec in node.decorator_list:
            if not isinstance(dec, ast.Call) or not isinstance(dec.func, ast.Attribute):
                continue
            method = dec.func.attr.lower()
            if method not in ROUTE_METHODS or not dec.args:
                continue
            if not isinstance(dec.args[0], ast.Constant) or not isinstance(dec.args[0].value, str):
                continue
            path = dec.args[0].value
            dec_src = ast.unparse(dec).lower()
            func_src = ast.unparse(node).lower()[:2000]
            # 装饰器里有 Depends(...) 即视为有依赖注入（可能是鉴权，也可能是分页等，
            # 报告里只写“鉴权提示”，需人工确认）；函数签名里的 Depends 同理。
            has_auth = "depends(" in dec_src or "depends(" in func_src.split("):")[0]
            score, level, reasons = score_route(method.upper(), path, node.name, has_auth)
            routes.append({
                "file": filename, "line": node.lineno, "method": method.upper(),
                "path": path, "handler": node.name, "has_auth_hint": bool(has_auth),
                "score": score, "level": level, "reasons": reasons,
                "mcp_recommendation": (
                    "禁止暴露到 MCP" if level in ("CRITICAL", "HIGH")
                    else "仅在鉴权+白名单后暴露" if level == "MEDIUM"
                    else "可暴露，仍建议只读白名单"),
            })
    return routes


def scan_path(root):
    root = Path(root)
    files = [root] if root.is_file() else sorted(root.rglob("*.py"))
    routes, errors = [], []
    for f in files:
        try:
            routes += scan_source(f.read_text(encoding="utf-8"), str(f))
        except (SyntaxError, UnicodeDecodeError) as e:
            errors.append({"file": str(f), "error": str(e)})
    return sorted(routes, key=lambda r: -r["score"]), errors


def whitelist_config(routes):
    allowed = [f"{r['method']} {r['path']}" for r in routes if r["level"] == "LOW"]
    denied = [f"{r['method']} {r['path']}" for r in routes if r["level"] in ("HIGH", "CRITICAL")]
    return {
        "mcp": {"default": "deny", "require_auth": True,
                "allow_readonly": allowed, "explicit_deny": denied,
                "note": "MEDIUM 端点逐个人工确认后再加入 allow；不要用通配符放行写操作。"},
    }


def render_report(routes, errors):
    counts = {lv: sum(1 for r in routes if r["level"] == lv)
              for lv in ("CRITICAL", "HIGH", "MEDIUM", "LOW")}
    lines = ["# FastAPI → MCP 暴露风险报告", "",
             f"共扫描到 {len(routes)} 个路由：CRITICAL {counts['CRITICAL']} / HIGH {counts['HIGH']} / "
             f"MEDIUM {counts['MEDIUM']} / LOW {counts['LOW']}", "",
             "| 等级 | 分数 | 方法 | 路径 | 处理函数 | 鉴权提示 | 建议 |",
             "|---|---|---|---|---|---|---|"]
    for r in routes:
        lines.append(f"| {r['level']} | {r['score']} | {r['method']} | `{r['path']}` | "
                     f"{r['handler']} | {'有' if r['has_auth_hint'] else '无'} | {r['mcp_recommendation']} |")
    lines += ["", "## 改造清单", "",
              "1. MCP 层默认 deny，只白名单放行 LOW 只读端点。",
              "2. HIGH/CRITICAL 端点禁止暴露；确需暴露先加鉴权依赖、审计日志与二次确认。",
              "3. 给 MCP 入口加独立 token，不要复用用户登录态裸奔。",
              "4. 写操作工具加参数上限与幂等键，防 Agent 误调用批量执行。",
              "5. 上线前用无 token 请求复测：应全部 401/403。", ""]
    if errors:
        lines += ["## 解析失败文件", ""] + [f"- {e['file']}: {e['error']}" for e in errors] + [""]
    lines.append("> 本工具是静态启发式扫描，不能替代人工审查与渗透测试；鉴权检测可能误报/漏报。")
    return "\n".join(lines) + "\n"


def main(argv=None):
    p = argparse.ArgumentParser(description="扫描 FastAPI 路由的 MCP 暴露风险")
    p.add_argument("path", help="FastAPI 源码文件或目录")
    p.add_argument("--out", default=None, help="报告输出目录（默认打印到 stdout）")
    p.add_argument("--fail-on", choices=["CRITICAL", "HIGH", "MEDIUM"], default=None,
                   help="存在该等级及以上端点时以退出码 2 结束（CI 用）")
    args = p.parse_args(argv)
    routes, errors = scan_path(args.path)
    report = render_report(routes, errors)
    config = whitelist_config(routes)
    if args.out:
        out = Path(args.out); out.mkdir(parents=True, exist_ok=True)
        (out / "mcp-risk-report.md").write_text(report, encoding="utf-8")
        (out / "mcp-whitelist.json").write_text(
            json.dumps(config, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"报告已写入 {out}/mcp-risk-report.md，共 {len(routes)} 个路由")
    else:
        print(report)
    if args.fail_on:
        order = {"LOW": 0, "MEDIUM": 1, "HIGH": 2, "CRITICAL": 3}
        if any(order[r["level"]] >= order[args.fail_on] for r in routes):
            return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
