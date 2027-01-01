#!/usr/bin/env node
const fs = require("node:fs");
const path = require("node:path");
const { createRequire } = require("node:module");
const { chromium, expect } = createRequire(path.resolve("package.json"))("@playwright/test");

const input = JSON.parse(fs.readFileSync(0, "utf8"));
const { url, proof, users, keys, title, code, mode } = input;
const launch = { executablePath: process.env.VCL_VERIFY_CHROMIUM };
const report = { mode, entries: [], failures: [] };
const keyPattern = /vcl_[A-Za-z0-9]{8}_[\w-]{43}/g;
const scrub = text => text.replace(keyPattern, "[redacted]");
const button = (page, name) => page.getByRole("button", { name, exact: true });
const link = (page, name) => page.getByRole("link", { name, exact: true });
const heading = (page, name) => page.getByRole("heading", { name, exact: true });

async function capture(page, name, action) {
  const snapshot = await page.locator("body").ariaSnapshot();
  if (snapshot !== scrub(snapshot)) throw Error("Credential visible in accessibility tree");
  await page.screenshot({ path: path.join(proof, name + ".png"), fullPage: true,
    mask: [page.locator("input"), page.locator("textarea")] });
  fs.writeFileSync(path.join(proof, name + ".aria.txt"), snapshot);
  report.entries.push({ name, action, path: new URL(page.url()).pathname });
}

async function login(page, i) {
  await page.goto(url + "/login");
  await heading(page, "登录 VC Link").waitFor();
  await page.getByLabel("API Key").fill(keys[i]);
  const response = page.waitForResponse(url + "/api/v1/auth/login");
  await button(page, "登录").click();
  const principal = await (await response).json();
  expect(principal.user.name).toBe(users[i]);
  expect(principal.role).toBe("dev");
  await heading(page, "收件箱").waitFor();
  if (page.viewportSize().width >= 1000) await expect(page.getByText(users[i], { exact: true })).toBeVisible();
  else await expect(link(page, code)).toBeVisible();
  await expect(link(page, "Key 管理")).toHaveCount(0);
}

async function baseline(browser) {
  for (const i of [0, 1]) {
    const page = await browser.newPage({ locale: "zh-CN" });
    page.setDefaultTimeout(8000);
    await page.goto(url + "/inbox");
    await expect(page).toHaveURL(/\/login\?next=/);
    await capture(page, "login-" + i, "Protected inbox redirects before sign-in");
    await login(page, i);
    await page.reload();
    await heading(page, "收件箱").waitFor();
    if (i === 0) {
      await expect(link(page, code)).toBeVisible();
      const row = page.getByRole("row").filter({ has: link(page, code) });
      await expect(row).toContainText(title);
      await expect(row).toContainText("负责人 " + users[i]);
    } else {
      await expect(page.getByText("没有待办", { exact: true })).toBeVisible();
      await expect(page.getByText(/你还没有加入任何项目/)).toBeVisible();
      await expect(link(page, code)).toHaveCount(0);
    }
    await capture(page, "inbox-" + i, "Sign in and reload as " + users[i]);
    await button(page, "退出登录").click();
    await expect(page).toHaveURL(/\/login$/);
    await page.goto(url + "/inbox");
    await expect(page).toHaveURL(/\/login\?next=/);
    await capture(page, "logout-" + i, "Sign out and revisit /inbox");
    await page.close();
  }
}

async function guide(page) {
  await expect(heading(page, "Agent 接入中心")).toBeVisible();
  for (const name of ["Codex", "Qoder", "DeepSeek Harness"]) {
    await button(page, name).click();
    await copyGuide(page, "复制给 " + name, [name, url + "/mcp", "【本机 .key 文件的绝对路径】", "whoami", "my_inbox"]);
    const opened = page.waitForEvent("download");
    await button(page, "下载当前指引").click();
    const file = await opened;
    const text = fs.readFileSync(await file.path(), "utf8");
    expect(text === scrub(text)).toBe(true);
    expect(text).toContain(name);
    for (const term of ["/mcp", "whoami", "my_inbox", "Key 文件路径", "仅向 vcl 子进程"]) expect(text).toContain(term);
    expect(text).not.toMatch(/设置 → MCP|Settings →|添加自定义 MCP/);
    expect(text).not.toMatch(/<!doctype html/i);
    const snippet = text.split("\n```\n")[1];
    if (name === "Codex") {
      expect(snippet).toBe("codex mcp add vc-link --url " + url + "/mcp --bearer-token-env-var VCL_API_KEY");
    } else if (name === "Qoder") {
      expect(JSON.parse(snippet)).toEqual({mcpServers: {"vc-link": {type: "http", url: url + "/mcp"}}});
    } else {
      expect(snippet).toMatch(/^- insert:\n    - id: mcp-vc-link/);
      expect(snippet).toContain("process.env.VCL_API_KEY");
    }
    if (page.viewportSize().width >= 1000) {
      fs.writeFileSync(path.join(proof, name.split(" ")[0] + ".md"), text);
    }
    report.entries.push({ name, action: "Download guide", file: scrub(file.suggestedFilename()) });
    await page.reload();
    await button(page, name).click();
    await button(page, "我已配置，直接验证").click();
    await copyGuide(page, "复制验证语", ["whoami", "my_inbox"]);
    await expect(page.getByText("已连接", { exact: true })).toHaveCount(0);
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  }
  for (const [tab, terms] of [
    ["MCP", ["Streamable HTTP", "/mcp"]],
    ["CLI", ["macOS", "Windows", "VCL_BASE_URL", "vcl auth whoami --json", "vcl inbox --json"]],
    ["Skill", ["vc-link", "vc-link-pm", "vc-link-dev", "vc-link-qa"]],
  ]) {
    await page.getByRole("tab", { name: tab, exact: true }).click();
    const content = page.getByRole("tabpanel").filter({ visible: true });
    for (const term of terms) await expect(content).toContainText(term);
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
    if (tab === "CLI") {
      await copyGuide(page, "复制给 DeepSeek Harness", ["Key 文件路径", "VCL_BASE_URL：" + url, "vcl inbox --json"]);
    }
    if (tab === "Skill") {
      const manifest = JSON.parse(fs.readFileSync(path.join(proof, "downloads.json"), "utf8"));
      for (const item of manifest.filter(file => file.kind === "skill")) {
        const role = item.name.split("-")[2] || "admin";
        await page.getByLabel("选择 Skill").selectOption(role);
        await copyGuide(page, "复制 Skill 安装提示词", [item.name, "DeepSeek Harness", "不读取凭据"]);
        const done = page.waitForEvent("download");
        await link(page, "下载 " + item.name + " ZIP").click();
        const download = await done;
        expect(download.suggestedFilename()).toBe(item.filename);
        const data = fs.readFileSync(await download.path());
        expect(require("node:crypto").createHash("sha256").update(data).digest("hex")).toBe(item.sha256);
        report.entries.push({ name: item.name, action: "Downloaded selected Skill and checked SHA-256" });
      }
    }
  }
  await page.getByRole("tab", { name: "Skill", exact: true }).press("Home");
  await expect(page.getByRole("tab", { name: "下载安装配置指引" })).toHaveAttribute("aria-selected", "true");
}

async function integrations(browser) {
  for (const [id, width, i] of [["nav", 1360, 1], ["direct", 390, 0]]) {
    const page = await copyPage(browser, { width, height: 860 });
    page.setDefaultTimeout(6500);
    await login(page, i);
    await capture(page, id + "-before", "Open inbox as " + users[i]);
    try {
      if (id === "nav") {
        const menu = page.getByRole("navigation", { name: "主导航" });
        const entry = link(menu, "Agent 接入中心");
        if (!(await entry.count())) throw Error("Missing nav link: Agent 接入中心");
        await entry.click();
      } else {
        await page.goto(url + "/integrations");
        await page.waitForURL(/\/(integrations|inbox)$/);
      }
      await expect(page).toHaveURL(url + "/integrations");
      await expect(heading(page, "Agent 接入中心")).toBeVisible();
      await capture(page, id + "-guide", "Open /integrations");
      await guide(page);
    } catch (error) {
      report.failures.push({ id, reason: scrub(error.message).slice(0, 380) });
    }
    await capture(page, id + "-after", "Result of " + id + " journey");
    await page.close();
  }
}

async function copyPage(browser, viewport) {
  const page = await browser.newPage({ locale: "zh-CN", viewport });
  page.setDefaultTimeout(6000);
  await page.addInitScript(() => {
    let pending;
    Object.defineProperty(navigator, "clipboard", {
      value: { writeText: async text => { pending = text; } },
    });
    window.consumeCopy = () => {
      const value = pending;
      pending = undefined;
      return value;
    };
    document.execCommand = () => false;
  });
  return page;
}

async function copyGuide(page, label, terms) {
  await button(page, label).click();
  await expect.poll(async () => {
    const text = await page.evaluate(() => window.consumeCopy());
    return typeof text === "string" && text === scrub(text) && terms.every(term => text.includes(term));
  }).toBe(true);
  report.entries.push({ name: label, action: "Checked guidance at isolated clipboard boundary" });
}

async function checkCopy(page, control, expected, id) {
  await control.click();
  await expect.poll(async () => (await page.evaluate(() => window.consumeCopy())) === expected).toBe(true);
  report.entries.push({ name: id, action: "Original key reached isolated clipboard boundary" });
}

async function adminCopy(browser) {
  const page = await copyPage(browser);
  await page.goto(url + "/login");
  await page.getByLabel("API Key").fill(input.admin);
  await button(page, "登录").click();
  await link(page, "Key 管理").click();
  await heading(page, "Key 管理").waitFor();
  const row = page.getByRole("row").filter({ hasText: keys[0].slice(4, 12) });
  await expect(row).toContainText(users[0]);
  await expect(page.getByRole("button", { name: /下载.*\.key/ })).toHaveCount(0);
  const text = await page.locator("main").innerText();
  if (scrub(text) !== text) throw Error("Admin list renders a raw Key");
  const reveal = row.getByRole("button", { name: /查看.*Key/ });
  const copy = row.getByRole("button", { name: /复制.*Key/ });
  if (!(await reveal.count()) || !(await copy.count())) {
    report.failures.push({ id: "KEY-02", reason: "Missing admin reveal or copy action" });
  } else {
    await checkCopy(page, copy, keys[0], "KEY-02");
    await reveal.click();
    await expect.poll(async () => (await page.locator("body").innerText()).includes(keys[0])).toBe(true);
    await button(page, "隐藏并关闭").click();
    await expect.poll(async () => (await page.locator("body").innerText()).includes(keys[0])).toBe(false);
    report.entries.push({ name: "admin-view", action: "Admin saw selected employee's original Key and cleared the dialog" });
  }
  await page.close();
}

async function account(browser) {
  await adminCopy(browser);
  const page = await copyPage(browser);
  await login(page, 1);
  const session = (await page.context().cookies(url)).find(c => c.name === "vcl_session");
  if (!session?.httpOnly || session.expires !== -1) throw Error("Expected nonpersistent default session");
  report.entries.push({ name: "default", action: "Ordinary sign-in", persistent: false, httpOnly: true });
  const menu = page.getByRole("navigation", { name: "主导航" });
  await capture(page, "key-nav", "Check navigation without a project");
  if (!(await link(menu, "我的 Key").count())) report.failures.push({ id: "KEY-01", reason: "Missing 我的 Key link" });
  else {
    await link(menu, "我的 Key").click();
    await expect(page).toHaveURL(url + "/me/keys");
  }
  await page.goto(url + "/me/keys");
  await page.locator("main h1").first().waitFor();
  if (new URL(page.url()).pathname !== "/me/keys") {
    report.failures.push({ id: "KEY-01-direct", reason: "Personal Key route redirected to " + new URL(page.url()).pathname });
  } else {
    await expect(heading(page, "我的 Key")).toBeVisible();
    await button(page, "复制我的 Key").waitFor();
    const content = await page.locator("main").innerText();
    if (scrub(content) !== content || content.includes(keys[0].slice(4, 12))) throw Error("Credential or other account exposed");
    if (!content.includes(keys[1].slice(4, 12))) throw Error("Current key prefix not listed");
    await capture(page, "personal-keys", "Only own masked keys, current key marked");
    await checkCopy(page, button(page, "复制我的 Key"), keys[1], "KEY-01");
    const prefix = keys[1].slice(4, 12);
    const save = button(page, "下载 .key 文件 " + prefix);
    let requests = 0;
    page.on("request", request => {
      if (request.url().endsWith("/download")) requests++;
    });
    await save.click();
    await button(page, "取消").click();
    expect(requests).toBe(0);
    await save.click();
    const pending = page.waitForEvent("download");
    await button(page, "确认下载").click();
    const file = await pending;
    try {
      expect(requests).toBe(1);
      expect(file.suggestedFilename()).toBe("vc-link-" + prefix + ".key");
      expect(fs.readFileSync(await file.path(), "utf8") === keys[1]).toBe(true);
      expect(await page.evaluate(() => window.consumeCopy() === undefined)).toBe(true);
      expect((await page.locator("body").innerText()).includes(keys[1])).toBe(false);
      report.entries.push({ name: "personal-file", action: "Confirmed single own Key download; matched issued value" });
    } finally {
      await file.delete();
    }
  }
  await page.close();

  const open = () => chromium.launchPersistentContext(input.profile, { ...launch, locale: "zh-CN" });
  let context = await open();
  try {
    const first = await context.newPage();
    await first.goto(url + "/login");
    await heading(first, "登录 VC Link").waitFor();
    await capture(first, "remember", "Check opt-in before entering a credential");
    const remember = first.getByRole("checkbox", { name: /记住此设备/ });
    if (!(await remember.count())) {
      report.failures.push({ id: "WEB-01", reason: "Missing 7-day opt-in" });
      return;
    }
    await expect(remember).not.toBeChecked();
    await remember.check();
    await first.getByLabel("API Key").fill(keys[0]);
    await button(first, "登录").click();
    await heading(first, "收件箱").waitFor();
    const cookie = (await context.cookies(url)).find(c => c.name === "vcl_session");
    const seconds = Math.round(cookie?.expires - Date.now() / 1000);
    if (!cookie?.httpOnly || cookie.sameSite !== "Lax" || Math.abs(seconds - 604800) > 60) {
      throw Error("Incorrect remembered cookie lifetime or flags");
    }
    const stored = await first.evaluate(() => JSON.stringify([localStorage, sessionStorage]));
    if (stored.includes(cookie.value) || stored !== scrub(stored)) throw Error("Plaintext persisted in web storage");
    await context.close();
    context = await open();
    const again = await context.newPage();
    await again.goto(url + "/inbox");
    await expect(heading(again, "收件箱")).toBeVisible();
    await expect(again.getByText(users[0], { exact: true })).toBeVisible();
    await capture(again, "reopened", "Restart browser with same disposable profile");
    await button(again, "退出登录").click();
    await expect(again).toHaveURL(/\/login$/);
    const response = await context.request.get(url + "/api/v1/auth/whoami", {
      headers: { Cookie: "vcl_session=" + cookie.value },
    });
    expect(response.status()).toBe(401);
    report.entries.push({ name: "WEB-02", action: "Logout invalidates the original session", seconds });
  } finally {
    await context.close();
  }
}

async function main() {
  if (!/^http:\/\/127\.0\.0\.1:\d+$/.test(url)) throw Error("Only a private runner may launch");
  const browser = await chromium.launch(launch);
  report.browser = browser.version();
  try {
    if (mode === "baseline") await baseline(browser);
    else if (mode === "v1") await integrations(browser);
    else if (mode === "account") await account(browser);
    else throw Error("Unsupported journey");
  } finally {
    await browser.close();
  }
}

main().catch(error => report.failures.push({ reason: scrub(error.message).slice(0, 480) }))
  .finally(() => {
    fs.writeFileSync(path.join(proof, "browser.json"), scrub(JSON.stringify(report, null, 2)));
    console.log("Playwright", report.browser, report.entries.length, "observations", report.failures);
    if (report.failures.length) process.exitCode = 1;
  });
