# 本地命令与远程 MCP

员工可从终端或工具对话查询身份与工作事项，不执行任何业务写操作。

## Sub-features

- `read` CLI 与 MCP 对同一账号给出一致的姓名、角色、项目和任务。
- `denied` 区分无项目的空结果、越权访问和凭据失效。

## How to get to it (user POV)

终端使用 `vcl`。Agent 可用远程 Streamable HTTP MCP，也可在有执行权限的环境运行 CLI。

## Driving it with vcl and FastMCP

Preconditions: 两位员工有有效 Agent Key。另有独立的已吊销 Key。

- **读取。** 执行 `.cursor/skills/verify-vc-link/verify baseline`，检查 `vcl auth whoami --json` 与 `vcl inbox --json` 退出码 0。
- **工具。** 经 Nginx 的 `/mcp` 列出工具后实际调用 `whoami` 与 `my_inbox`。对照两份 MCP 结果、CLI 输出和网页。
- **拒绝。** 新人执行 `vcl task context TASK-001 --project CHECK --json` 应返回 FORBIDDEN、退出码 4；吊销凭据查身份应为 KEY_REVOKED、退出码 3。
- **回读。** 核对 `readback.json`，原任务仍在。正式发布还需查业务变更记录，登录审计不属于修改任务。

## Gotchas

服务根地址不能包含 `/api/v1`。本地 SDK 调用不能代替三款真实桌面 Agent 的授权、配置和执行。
任务编号以本轮创建结果为准。若未创建，报告前置失败。
