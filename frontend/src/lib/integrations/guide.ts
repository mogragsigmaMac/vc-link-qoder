import type { Role } from "../../api/types";
import type { Bundle } from "../bundles";
import { formatSize } from "../format";

export type Platform = "macOS" | "Windows";
export const tabs = ["下载安装配置指引", "MCP", "CLI", "Skill"] as const;

interface Client {
  name: string;
  site: string;
  docs: string;
  entry: string;
  authPreview: string;
  authorization: string;
  snippetLabel: string;
  snippet: (url: string) => string;
  skills: string;
}

export const clients = {
  codex: {
    name: "Codex",
    site: "https://developers.openai.com/codex/quickstart/",
    docs: "https://developers.openai.com/codex/mcp/",
    entry: "设置 → MCP 服务器 → 添加服务器",
    authPreview: "Codex 从本机环境变量读取 Bearer 令牌。可信入口会提供服务地址和可复制的 Codex CLI 配置命令。",
    authorization: "将 Bearer 令牌的环境变量名填为 VCL_API_KEY。在本机为 Codex 的启动环境配置该变量，保存后重启。如果已安装 Codex CLI，也可以用下方命令代替手动添加。",
    snippetLabel: "Codex CLI 命令",
    snippet: (url) => `codex mcp add vc-link --url ${url} --bearer-token-env-var VCL_API_KEY`,
    skills: "解压后把技能文件夹放进 ~/.agents/skills/，确认有 vc-link/SKILL.md。共享目录只需安装一份。新建会话并在技能列表中确认名称。",
  },
  qoder: {
    name: "Qoder",
    site: "https://qoder.com/download",
    docs: "https://docs.qoder.com/zh/qoder/connectors",
    entry: "桌面端 → 扩展 → 连接器 → 添加自定义 MCP",
    authPreview: "Qoder 桌面端支持表单和 JSON 导入。可信入口提供不含密钥的 JSON 模板，授权信息由本机连接器管理。",
    authorization: "用 JSON 导入下方服务，或用表单填写。模板不含授权头，在本机的连接器设置中添加 Authorization 请求头，值为 Bearer、一个空格和个人 Key。保存并启用，重新打开对话。",
    snippetLabel: "Qoder JSON",
    snippet: (url) => JSON.stringify({ mcpServers: { "vc-link": { type: "http", url } } }, null, 2),
    skills: "打开桌面端的“扩展 → 技能 → 添加技能 → 上传 Skill”。一次只导入一个 ZIP，不用解压。先基础包，再岗位包，在技能列表确认名称。",
  },
  dsh: {
    name: "DeepSeek Harness",
    site: "https://www.deepseek.com/download/",
    docs: "https://github.com/deepseek-ai/deepseek-harness/blob/master/packages/mcp/mcp-client/README.md",
    entry: "桌面端 Settings → MCP 服务器管理",
    authPreview: "桌面端在 Settings 中管理连接。使用自定义 profile 时，可信入口会提供 cordis.patch.yml 插入片段，无需替换原配置。",
    authorization: "桌面端在本机设置 Bearer 授权并重新加载。仅使用自定义 profile 时，确认已安装 dsh-mcp-client 并在启动环境设置 VCL_API_KEY，把下方列表项加入该 profile 的 cordis.patch.yml，保留其他条目。移除时只删对应的插入项。",
    snippetLabel: "Harness 自定义 profile · cordis.patch.yml",
    snippet: (url) => [
      "- insert:",
      "    - id: mcp-vc-link",
      "      name: '@deepseek-ai/dsh-mcp-client'",
      "      config:",
      "        serverName: vc-link",
      "        transport: streamable-http",
      `        url: '${url}'`,
      "        headers:",
      "          Authorization: !!js '`Bearer ${process.env.VCL_API_KEY}`'",
    ].join("\n"),
    skills: "默认扫描开启时，将解压后的技能文件夹放入 ~/.agents/skills/；仅供 Harness 使用可放 ~/.dsh/skills/。检查当前 profile 的扫描路径，已共享的技能无需重复安装。",
  },
} satisfies Record<string, Client>;

export type Agent = keyof typeof clients;

export const skills = {
  admin: { name: "vc-link", title: "基础", task: "按项目列出我的待办。" },
  pm: { name: "vc-link-pm", title: "产品", task: "列出我指定的需求关联的 PRD 和未处理影响。" },
  dev: { name: "vc-link-dev", title: "研发", task: "读取我待办中第一条开发任务的上下文，列出依赖和验收条件。" },
  qa: { name: "vc-link-qa", title: "测试", task: "检查我指定的测试基线和证据缺口，先不要提交反馈。" },
} satisfies Record<Role, {name: string; title: string; task: string}>;

export const untrusted = "所有指引和示例均可查看。下载文件或复制配置需使用可信 HTTPS 地址或受保护的本地隧道。请勿在此输入 Key。";
export const safety = "请在本机填写个人 API Key，不要发到对话、脚本或代码仓库中。建议单独使用一把 Agent Key。";
export const result = "两次查询均成功，姓名、角色和待办与工作台一致，就算接通。暂无待办也正常。";
export const mcpError = "看不到工具时，确认启用了正确的服务和配置，检查 MCP 端点和隧道，再重载客户端。认证失败请核实启动环境和 Key 状态。身份不符时先停用连接，检查账号及项目权限。";
export const mcpRemove = "在添加服务的同一位置只删除 vc-link，保留其他连接，再重载客户端。";
export const mcpPermissions = "Agent 会获得你账号范围内的工具权限。首次验证只允许查询身份和待办。";
export const cliCommands = "vcl auth whoami --json\nvcl inbox --json";
export const cliReads = "vcl project list --json\nvcl task context TASK-001 --project VCL --json";
export const cliWrite = "vcl evidence upload --project VCL --file run.log --kind log --json";
export const cliError = "连接失败时，检查服务根地址、隧道和 Key 有效期。终端可用而 Agent 报错时，核对它的执行主机、PATH 和启动环境。重启应用或指定 vcl 的绝对路径。只授权本次只读命令。";
export const cliRemove = "升级前备份旧程序，验证新版后再替换。卸载只移除 vcl 程序及专用 PATH 条目，保留 ~/.config/vcl 和其他配置。";
export const skillError = "未发现技能时，检查是否多解压了一层、技能重名或扫描目录不符。更新前备份旧版，不覆盖自定义内容。移除时只删除所选技能，其他岗位包仍在使用时请保留基础包。";

export function createGuide(agent: Agent, platform: Platform, role: Role, origin: string | null) {
  const client = clients[agent];
  const url = origin ? `${origin}/mcp` : null;
  const windows = platform === "Windows";
  const skill = skills[role];
  const readOnly = "只报告我的姓名、角色和按项目分组的待办，没有就说暂无。失败时停止并说明原因。不要修改数据、读取凭据或打印环境变量。";
  return {
    agent, client, platform, role, skill, url,
    setup: url && `请帮我在本机的 ${client.name} 添加 VC Link。使用 Streamable HTTP，服务名 vc-link，地址 ${url}。同名同地址请复用；有冲突先说明差异。修改前先展示范围并等我确认，保留原配置。凭据由我在本机填写，请勿读取或输出凭据。`,
    snippet: url && client.snippet(url),
    verify: `请在 ${client.name} 中通过 VC Link 的 MCP 实际调用 whoami 和 my_inbox。${readOnly}`,
    install: windows
      ? "解压后把包含 vcl.cmd 的 vcl 文件夹整体放在固定位置，将这个目录加入当前用户的 PATH。重新打开 PowerShell。"
      : "解压后把 vcl/vcl 放到 ~/.local/bin/，确认该目录已在 PATH 中。重新打开终端。",
    base: origin && (windows ? `$env:VCL_BASE_URL = '${origin}'` : `export VCL_BASE_URL='${origin}'`),
    credential: "VCL_BASE_URL 必须是服务根地址，不带 /api/v1 或 /mcp。上面的命令只对当前终端有效。请在本机为终端和 Agent 的启动环境设置 VCL_BASE_URL 与 VCL_API_KEY（个人 Key），再重启 Agent。" +
      (windows ? "" : "也可把 Key 单独存放在 ~/.config/vcl/credentials，文件权限必须为 0600。"),
    cliVerify: `请在 ${client.name} 的执行环境中只运行 vcl auth whoami --json 和 vcl inbox --json。${readOnly}`,
    skillVerify: `请在 ${client.name} 中调用 ${skill.name}。${skill.task}只读取 VC Link 的真实数据，不要修改项目或输出凭据。缺少上下文时提示我选择有权限的项目或条目。`,
  };
}

export type Guide = ReturnType<typeof createGuide>;

export function packageInfo(file: Bundle) {
  return `${file.name} · ${file.version} · ${formatSize(file.bytes)}`;
}

export function markdown(g: Guide, files: Bundle[]): string {
  if (!g.url || !g.base || !g.snippet) return untrusted;
  const hasCli = files.some(file => file.kind === "cli" && file.platform === g.platform);
  const packages = files.map(file =>
    `- ${packageInfo(file)} · ${file.filename}\n  - SHA-256: ${file.sha256}`,
  );
  const block = (text: string) => ["```", text, "```"].join("\n");
  return [
    `# VC Link V1 · ${g.client.name} 下载安装配置指引`,
    `[安装客户端](${g.client.site})。${safety}`,
    "## 直接连接 MCP",
    mcpPermissions, g.setup, g.client.entry, g.client.authorization, block(g.snippet),
    g.verify, result, mcpError, mcpRemove,
    `## 使用 CLI · ${g.platform}（可代替 MCP）`,
    "先运行 vcl --help，已有客户端可以跳过安装。",
    hasCli ? g.install : "当前平台没有独立包。尚未安装 vcl 请改用 MCP。",
    block(g.base), g.credential,
    block(cliCommands), g.cliVerify, cliError, cliRemove,
    `## Skill · ${g.skill.title}（可选）`,
    "先接通 MCP 或 CLI。岗位包依赖基础包 vc-link，每个包包含同名目录下的 SKILL.md。",
    g.client.skills, g.skillVerify, skillError,
    "## 所选文件",
    "来源：VC Link 项目构建。仅从可信入口下载，请核对文件名、系统和校验值。没有匹配包时可直接使用 MCP。",
    ...packages,
  ].join("\n\n") + "\n";
}
