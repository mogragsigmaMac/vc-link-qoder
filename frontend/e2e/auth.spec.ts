import { ADMIN_KEY, expect, signIn, test } from "./fixtures";

test("a key opens the inbox, and an invalid key is refused", async ({ newPage, team }) => {
  const page = await newPage();

  await page.goto(`/p/${team.project}/prds`);
  await expect(page).toHaveURL(/\/login\?next=/);
  await expect(page.getByRole("status")).toHaveCount(0);
  const keyError = page.getByRole("alert").filter({ hasText: "Key 无效" });
  await expect(keyError).toHaveCount(0);

  await signIn(page, `${ADMIN_KEY.slice(0, -4)}zzzz`);
  await expect(keyError).toHaveText("Key 无效，请检查是否完整复制。");
  await expect(page).toHaveURL(/\/login/);

  await page.goto("/login");
  await signIn(page, team.people.pm.key);
  await expect(page).toHaveURL(/\/inbox$/);
  await expect(page.getByRole("heading", { name: "收件箱" })).toBeVisible();
  await expect(page.getByText(team.people.pm.name)).toBeVisible();
  await expect(page.getByRole("link", { name: "Key 管理" })).toHaveCount(0);

  await page.reload();
  await expect(page.getByRole("heading", { name: "收件箱" })).toBeVisible();

  await page.getByRole("button", { name: "退出登录" }).click();
  await expect(page).toHaveURL(/\/login$/);
  await page.goto("/inbox");
  await expect(page).toHaveURL(/\/login/);
});
