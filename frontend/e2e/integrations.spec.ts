import { ADMIN_KEY, expect, openModule, test } from "./fixtures";

test("public onboarding copies client prompts without including the page origin or offering downloads", async ({ openAs }) => {
  const page = await openAs(ADMIN_KEY);
  await page.evaluate(() => {
    Object.defineProperty(navigator, "clipboard", {
      value: { writeText: async (text: string) => { document.body.dataset.prompt = text; } },
    });
  });
  await openModule(page, "Agent 接入中心");
  const panel = page.getByRole("tabpanel");
  const tab = (name: string) => page.getByRole("tab", { name, exact: true });
  const checkCopy = async (label: string, expected: string[]) => {
    await expect(panel.locator('a[download], [role="alert"]')).toHaveCount(0);
    await expect(panel).not.toContainText(new URL(page.url()).origin);
    await expect(panel).not.toContainText(/预览模式|HTTPS|Settings →|设置 → MCP/);
    await page.evaluate(() => { delete document.body.dataset.prompt; });
    await panel.getByRole("button", { name: label, exact: true }).click();
    const copy = await page.evaluate(() => document.body.dataset.prompt ?? "");
    expect(!copy.includes(ADMIN_KEY) && !/https?:|vcl_[a-z0-9]{8}_/i.test(copy)).toBe(true);
    for (const term of expected) expect(copy.includes(term)).toBe(true);
  };

  await expect(page.getByRole("button", { name: "下载当前指引" })).toHaveCount(0);
  const path = "【本机 .key 文件的绝对路径】";
  for (const name of ["Codex", "Qoder", "DeepSeek Harness"]) {
    await panel.getByRole("button", { name, exact: true }).click();
    await checkCopy("复制给 " + name, [name, path, "先问我", "whoami 和 my_inbox"]);
  }
  await panel.getByRole("button", { name: "我已配置，直接验证" }).click();
  await checkCopy("复制验证语", ["whoami", "my_inbox"]);

  await tab("MCP").click();
  await checkCopy("复制给 DeepSeek Harness", ["Streamable HTTP", "自定义 profile", path]);
  await tab("CLI").click();
  await panel.getByRole("button", { name: "Windows" }).click();
  await checkCopy("复制给 DeepSeek Harness", ["Windows", "vcl auth whoami --json", "vcl inbox --json", path]);

  await tab("Skill").click();
  await panel.getByLabel("选择 Skill").selectOption("qa");
  await checkCopy("复制 Skill 安装提示词", ["DeepSeek Harness", "vc-link-qa"]);
  await panel.getByText("预览 vc-link-qa 的 SKILL.md").click();
  await expect(panel.getByText(/# 测试与证据检查/)).toBeVisible();
  await expect(panel.getByText(/仅供 Harness 使用/)).toBeVisible();

  await openModule(page, "我的 Key");
  await expect(page.getByRole("button", { name: /下载.*\.key/ }).first()).toBeVisible();
  await expect(page.getByRole("button", { name: "复制我的 Key" })).toHaveCount(0);
});
