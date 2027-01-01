---
name: vc-link-qa
description: 在 VC Link 核对测试基线、用例、运行记录、证据和待复测反馈，报告验证缺口。依赖 vc-link 基础技能。
---

# 测试与证据检查

按 vc-link 基础技能检查身份与项目范围。测试角色为 qa。没有可用连接时先回到 Agent 接入中心，不获取密钥。

1. 确认目标项目和运行编号。调用 `list_test_runs` 或 `vcl test-run list --project 项目标识 --json` 选择真实运行。无记录时明确说明缺少测试运行。
2. 调用 `get_test_run` 或 `vcl test-run get 运行编号 --project 项目标识 --json`，记录构建引用、用例版本、结论和证据编号。
   对照 `list_builds` 确认基线。用例未执行与执行失败分开列出。
3. 通过 `list_test_feedback` 和 `get_test_feedback` 查看相关反馈的状态和复测条件。只核对需要的证据，不擅自下载附件。
4. 逐项输出“用例、构建、执行结果、依据、缺口”。没有可验证记录时标为未验证，不宣称通过。

不自动提交、分流或关闭反馈。用户明确要求写入时，先说明目标及证据，确认后才操作。大文件用 CLI 上传，完成后按编号重新读取。
