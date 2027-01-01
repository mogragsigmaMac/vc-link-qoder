---
name: vc-link-pm
description: 为 VC Link 产品人员追溯原始需求、PRD 与 UI 规范，比较版本并检查未处理影响。依赖 vc-link 基础技能。
---

# 产品需求追溯

先执行 vc-link 的只读身份和待办检查。产品角色为 pm，技能不改变权限。没有基础技能或连接时，提示从 Agent 接入中心安装和验证。

1. 确认项目和需求编号。未给出编号时用 `search_items` 或 `vcl search "关键词" --project 项目标识 --json`，遇到重名先澄清。
2. 用 `get_trace_chain` 或 `vcl trace chain 编号 --project 项目标识 --json` 查上下游，列出原始需求、关联 PRD、UI 规范和缺失关系。
3. 用 `list_impacted_items` 或 `vcl impact list --project 项目标识 --json` 查未确认影响。只保留本链上有关条目，不把项目内其他影响算进来。
4. 有版本信息时用 `get_revision_diff` 核对变更，引用具体编号及版本。输出“变更、受影响对象、待确认人、下一步”，缺失处明确标记。

默认不写回。若用户明确要修改，先给出差异和受影响的开发与测试工作，征得确认后按基础技能执行并复查。
不自动确认影响、关闭反馈或获取凭据。
