import { ADMIN_KEY, expect, openModule, test } from "./fixtures";

test("HTTP preview shows setup, MCP, CLI and Skill content without configuring a connection", async ({ openAs }) => {
  const page = await openAs(ADMIN_KEY);
  await openModule(page, "Agent 接入中心");
  const panel = page.getByRole("tabpanel");
  const tab = (name: string) => page.getByRole("tab", { name, exact: true });
  const previewOnly = async () => {
    await expect(panel).toContainText("HTTP 预览模式");
    await expect(panel.locator("a[download]")).toHaveCount(0);
    await expect(panel.getByRole("button", { name: /^复制/ })).toHaveCount(0);
    await expect(panel).not.toContainText(new URL(page.url()).origin);
  };

  await expect(page.getByRole("button", { name: "下载当前指引" })).toBeDisabled();
  await previewOnly();
  await expect(panel.getByText("设置 → MCP 服务器 → 添加服务器")).toBeVisible();
  await panel.getByRole("button", { name: "查看连接参数" }).click();
  await expect(panel.getByText(/传输方式 Streamable HTTP/)).toBeVisible();
  await panel.getByRole("button", { name: "查看验证示例" }).click();
  await expect(panel.getByText(/whoami 和 my_inbox/)).toBeVisible();

  await tab("MCP").click();
  await panel.getByRole("button", { name: "Qoder", exact: true }).click();
  await expect(panel.getByText(/添加自定义 MCP/)).toBeVisible();
  await expect(panel.getByText(/JSON 模板/)).toBeVisible();
  await previewOnly();

  await tab("CLI").click();
  await panel.getByRole("button", { name: "Windows" }).click();
  await expect(panel.getByText(/vcl auth whoami --json/).first()).toBeVisible();
  await expect(panel.getByText(/vcl inbox --json/).first()).toBeVisible();
  await previewOnly();

  await tab("Skill").click();
  await panel.getByRole("button", { name: "DeepSeek Harness" }).click();
  await panel.getByLabel("选择 Skill").selectOption("qa");
  await panel.getByText("预览 vc-link-qa 的 SKILL.md").click();
  await expect(panel.getByText(/# 测试与证据检查/)).toBeVisible();
  await expect(panel.getByText(/仅供 Harness 使用/)).toBeVisible();
  await previewOnly();
});
