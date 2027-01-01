import { ADMIN_KEY, choose, expect, openModule, test } from "./fixtures";

test("an admin runs a project's access, and a revoked key ends its session", async ({ openAs }) => {
  const admin = await openAs(ADMIN_KEY);
  const suffix = Date.now().toString(36).toUpperCase();
  const project = `ADM${suffix}`;
  const member = `陈晨${suffix}`;

  await openModule(admin, "项目");
  await admin.getByRole("button", { name: "新建项目" }).first().click();
  const creating = admin.getByRole("dialog", { name: "新建项目" });
  await creating.getByLabel("项目标识").fill(project);
  await creating.getByLabel("名称").fill("官网改版");
  await creating.locator(".ant-modal-footer").getByRole("button", { name: "创建" }).click();
  await expect(admin.getByRole("row", { name: new RegExp(project) })).toContainText("启用");

  await openModule(admin, "成员与角色");
  await admin.getByRole("button", { name: "添加成员" }).click();
  const adding = admin.getByRole("dialog", { name: "添加成员" });
  await adding.getByLabel("姓名").fill(member);
  await choose(adding, "角色", "产品");
  await choose(adding, "加入项目", project);
  await adding.getByRole("button", { name: "添加" }).click();
  await expect(admin.getByRole("row", { name: new RegExp(member) })).toContainText("官网改版");

  await openModule(admin, "Key 管理");
  await admin.getByRole("button", { name: "签发 Key" }).click();
  const issuing = admin.getByRole("dialog", { name: "签发 Key" });
  await choose(issuing, "成员", member);
  await issuing.getByLabel("用途").fill("办公电脑");
  await issuing.getByRole("button", { name: "签发" }).click();
  const issued = admin.getByRole("dialog", { name: `${member} 的新 Key` });
  await expect(issued.getByText(/成员登录后可在“我的 Key”下载自己的文件/)).toBeVisible();
  const apiKey = await issued.getByLabel("新 Key").innerText();
  expect(apiKey).toMatch(/^vcl_[A-Za-z0-9]{8}_[A-Za-z0-9_-]{43}$/);
  await admin.context().grantPermissions(["clipboard-read", "clipboard-write"]);
  await issued.getByRole("button", { name: "复制" }).click();
  await expect(issued.getByRole("button", { name: "已复制" })).toBeVisible();
  expect(await admin.evaluate(() => navigator.clipboard.readText())).toBe(apiKey);
  await issued.getByRole("button", { name: "我已保存，关闭" }).click();
  await expect(issued).toBeHidden();
  await expect(admin.getByText(apiKey)).toHaveCount(0);

  const row = admin.getByRole("row", { name: new RegExp(member) });
  await expect(row).toContainText("从未使用");
  const person = await openAs(apiKey);
  await openModule(person, "PRD");
  await admin.reload();
  await expect(row).toContainText("Web");
  await expect(row).not.toContainText("从未使用");

  await row.getByRole("button", { name: /^吊销/ }).click();
  const revoking = admin.getByRole("dialog", { name: `吊销 ${member} 的 Key？` });
  await revoking.getByRole("button", { name: "吊销" }).click();
  await expect(row).toContainText("已吊销");

  // The open page finds out on its next action and explains why.
  await openModule(person, "原始需求");
  await expect(person).toHaveURL(/\/login/);
  await expect(person.getByRole("status")).toContainText("Key 已被吊销");

  // The last admin key cannot be revoked, or nobody could get back in.
  await admin
    .getByRole("row", { name: /当前登录使用/ })
    .getByRole("button", { name: /^吊销/ })
    .click();
  const own = admin.getByRole("dialog", { name: /^吊销/ });
  await own.getByRole("button", { name: "吊销" }).click();
  await expect(own.getByRole("alert")).toContainText("最后一把有效 Key，不能吊销");
  await own.getByRole("button", { name: "取消" }).click();

  await openModule(admin, "项目");
  await admin.getByRole("button", { name: "归档 官网改版" }).click();
  await admin
    .getByRole("dialog", { name: "归档 官网改版？" })
    .getByRole("button", { name: "归档" })
    .click();
  await expect(admin.getByRole("row", { name: new RegExp(project) })).toContainText("已归档");
});
