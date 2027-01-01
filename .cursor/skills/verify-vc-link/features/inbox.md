# 登录与收件箱

普通员工登录后只看到自己负责的事项。没有项目的员工仍能进入工作台。

## Sub-features

- `login` 保护未登录访问，刷新后继续使用。
- `assigned` 核对分派给本人的任务和负责人。
- `empty` 区分空收件箱和认证失败。
- `logout` 退出后受保护页面不再可用。

## How to get to it (user POV)

打开 `/inbox` 或 `/login`。输入个人 API Key，点“登录”。已登录时可从主导航进入收件箱。

## Driving it with Playwright

Preconditions: 两位员工可登录，只有“验收研发”是 CHECK 成员。

- **登录。** 执行 `.cursor/skills/verify-vc-link/verify baseline`。从受保护地址跳转到登录页，再由表单进入收件箱。
- **查看。** 刷新后同一行包含任务链接、标题和本人姓名。“验收新人”显示“没有待办”和未加入项目说明。
- **退出。** 点击“退出登录”再访问收件箱，回到登录页。按编号对照 login、inbox 和 logout 三组 PNG 与 ARIA。
- **补测。** 正式回归从主导航点“收件箱”再打开同一任务，确认链接和详情编号一致。

## Gotchas

刷新只验证当前浏览器会话。关掉浏览器再开的行为见[持久登录](session.md)。
不要用管理员汇总待办代替个人收件箱。
