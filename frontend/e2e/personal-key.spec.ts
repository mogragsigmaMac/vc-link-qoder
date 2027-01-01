import { readFile } from "node:fs/promises";
import { ADMIN_KEY, expect, openModule, test } from "./fixtures";

test("HTTP personal files persist across reload for all roles without enabling reveal", async ({ openAs, team }) => {
  for (const original of [ADMIN_KEY, team.people.pm.key, team.people.dev.key, team.people.qa.key]) {
    const page = await openAs(original);
    const prefix = original.slice(4, 12);
    let downloads = 0;
    let reveals = 0;
    page.on("request", request => {
      if (request.url().endsWith("/download")) downloads++;
      if (request.url().endsWith("/reveal")) reveals++;
    });
    await openModule(page, "Agent 接入中心");
    await page.getByRole("tabpanel").getByRole("link", { name: "我的 Key" }).click();
    await expect(page).toHaveURL(/\/me\/keys$/);
    await page.reload();
    const save = page.getByRole("button", { name: "下载 .key 文件 " + prefix });
    await expect(save).toBeVisible();
    await expect(page.getByRole("button", { name: "复制我的 Key" })).toHaveCount(0);
    await expect(page.locator("main")).not.toContainText("可信入口");
    await save.click();
    await page.getByRole("button", { name: "取消" }).click();
    expect(downloads).toBe(0);
    await save.click();
    const waiting = page.waitForEvent("download");
    await page.getByRole("button", { name: "确认下载" }).click();
    const result = await waiting;
    try {
      expect(result.suggestedFilename()).toBe("vc-link-" + prefix + ".key");
      expect((await readFile(await result.path(), "utf8")) === original).toBe(true);
      expect(downloads).toBe(1);
      expect(reveals).toBe(0);
      const leaked = await page.evaluate(() =>
        /vcl_[A-Za-z0-9]{8}_[\w-]{43}/.test(
          document.body.innerText + JSON.stringify(localStorage) + JSON.stringify(sessionStorage),
        ));
      expect(leaked).toBe(false);
    } finally {
      await result.delete();
    }
  }
});
