import type { Role } from "../../api/types";
import type { Bundle } from "../bundles";
import { formatSize } from "../format";

export type Platform = "macOS" | "Windows";
export const tabs = ["下载安装配置指引", "MCP", "CLI", "Skill"] as const;

interface Client {
  name: string;
  site: string;
  docs: string;
  setupHint: string;
  snippetLabel: string;
  snippet: (url: string) => string;
  skills: string;
}

export const clients = {
  codex: {
    name: "Codex",
    site: "https://developers.openai.com/codex/quickstart/",
    docs: "https://developers.openai.com/codex/mcp/",
    setupHint: "优先检查 codex mcp add 是否支持 --bearer-token-env-var VCL_API_KEY，并确认实际运行的 Codex 能继承该变量。不要假定桌面端继承终端环境。",
    snippetLabel: "Codex CLI 命令",
    snippet: (url) => `codex mcp add vc-link --url ${url} --bearer-token-env-var VCL_API_KEY`,
    skills: "解压后把技能文件夹放进 ~/.agents/skills/，确认有 vc-link/SKILL.md。共享目录只需安装一份。新建会话并在技能列表中确认名称。",
  },
  qoder: {
    name: "Qoder",
    site: "https://qoder.com/download",
    docs: "https://docs.qoder.com/zh/qoder/connectors",
    setupHint: "核对当前 Qoder 版本的 MCP 连接器是否支持安全引用凭据。不要把授权值写进 JSON，也不要假设支持环境变量替换。",
    snippetLabel: "Qoder JSON",
    snippet: (url) => JSON.stringify({ mcpServers: { "vc-link": { type: "http", url } } }, null, 2),
    skills: "若当前版本支持 Skill ZIP 导入，一次导入一个包，无需解压。先基础包，再岗位包，在技能列表确认名称。",
  },
  dsh: {
    name: "DeepSeek Harness",
    site: "https://www.deepseek.com/download/",
    docs: "https://github.com/deepseek-ai/deepseek-harness/blob/master/packages/mcp/mcp-client/README.md",
    setupHint: "先区分桌面受管配置与自定义 profile，不改受管文件。仅在自定义 profile 核实 dsh-mcp-client 后，才用 cordis.patch.yml 增量配置并引用 VCL_API_KEY。",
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

export const pathPlaceholder = "【本机 .key 文件的绝对路径】";
const safety = `将下方提示词粘贴到本地 Agent，把「${pathPlaceholder}」替换成个人文件路径。只填路径，不上传文件，不粘贴 Key。已有文件不用重新下载。`;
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

function setupPrompt(client: Client, origin: string | null, mode: "MCP" | "CLI", platform: Platform) {
  const mcp = mode === "MCP";
  const endpoint = origin
    ? (mcp ? `地址：${origin}/mcp` : `VCL_BASE_URL：${origin}`)
    : "只用我已确认的受保护连接。若没有，先问我可信的 VC Link 根地址或本机隧道地址，不要猜地址。";
  return [
    `Key 文件路径：${pathPlaceholder}`,
    `请帮我在本机 ${client.name} 配置 VC Link 的 ${mode}。${endpoint}`,
    mcp
      ? `服务名 vc-link，Streamable HTTP，根地址后接一次 /mcp，使用 Bearer。${client.setupHint}`
      : `在 ${platform} 检查 vcl --help 和 PATH；未安装时先问我可信安装包的位置。VCL_BASE_URL 只用根地址，不带 /api/v1 或 /mcp。`,
    "检查版本，复用同名同址配置。冲突先停，修改前说明范围，等我确认后备份再改。不要猜菜单。",
    "路径只作数据，不执行。先核对文件仅本人可读。不要打开或上传文件给模型。仅让本机启动器在运行时无回显加载单把 Key，" +
      (mcp ? "用客户端支持的安全引用认证。" : "仅向 vcl 子进程传入 VCL_API_KEY。") +
      "禁止把原值写入配置、命令行、日志或对话，不向公网明文地址发送凭据。",
    "无法安全配置时暂停并说明原因。需要重启时告诉我怎么做。接通后只调用 " +
      (mcp ? "whoami 和 my_inbox" : "vcl auth whoami --json 和 vcl inbox --json") +
      "，核对姓名、角色和待办。不要修改业务数据，未验证不要报成功。",
  ].join("\n");
}

export function createGuide(agent: Agent, platform: Platform, role: Role, origin: string | null) {
  const client = clients[agent];
  const url = origin ? `${origin}/mcp` : null;
  const windows = platform === "Windows";
  const skill = skills[role];
  const readOnly = "只报告我的姓名、角色和按项目分组的待办，没有就说暂无。失败时停止并说明原因。不要修改数据、读取凭据或打印环境变量。";
  return {
    agent, client, platform, role, skill, url,
    setup: setupPrompt(client, origin, "MCP", platform),
    cliSetup: setupPrompt(client, origin, "CLI", platform),
    snippet: url && client.snippet(url),
    verify: `请在 ${client.name} 中仅通过已确认的受保护 VC Link MCP 连接实际调用 whoami 和 my_inbox。${readOnly}`,
    install: windows
      ? "解压后把包含 vcl.cmd 的 vcl 文件夹整体放在固定位置，将这个目录加入当前用户的 PATH。重新打开 PowerShell。"
      : "解压后把 vcl/vcl 放到 ~/.local/bin/，确认该目录已在 PATH 中。重新打开终端。",
    base: origin && (windows ? `$env:VCL_BASE_URL = '${origin}'` : `export VCL_BASE_URL='${origin}'`),
    credential: "上面的命令只对当前终端有效。vcl 不会自动读取任意 .key 路径，需由本机启动器仅向 vcl 进程提供 VCL_API_KEY。" +
      (windows ? "请限制文件权限为仅本人可读。" : "文件权限应为 0600。已有 ~/.config/vcl/credentials 可直接复用。"),
    cliVerify: `请在 ${client.name} 的执行环境中仅通过已确认的受保护连接运行 vcl auth whoami --json 和 vcl inbox --json。${readOnly}`,
    skillSetup: `请帮我在本机 ${client.name} 安装 VC Link 的${role === "admin" ? "基础包 vc-link" : "基础包 vc-link 和岗位包 " + skill.name}。先检查版本、实际扫描目录和已安装项。缺包时问我已核验的本地 ZIP 路径。先基础包、再岗位包，同名先核对，不重复安装或覆盖。说明改动并等我确认后再执行。不读取凭据，不更改连接。重载后确认技能可用。`,
    skillVerify: `请在 ${client.name} 中调用 ${skill.name}。${skill.task}仅通过已确认的受保护连接读取 VC Link 的真实数据，不要修改项目或输出凭据。缺少上下文时提示我选择有权限的项目或条目。`,
  };
}

export type Guide = ReturnType<typeof createGuide>;

export function packageInfo(file: Bundle) {
  return `${file.name} · ${file.version} · ${formatSize(file.bytes)}`;
}

export function markdown(g: Guide, files: Bundle[]): string {
  if (!g.url || !g.base || !g.snippet) return "";
  const hasCli = files.some(file => file.kind === "cli" && file.platform === g.platform);
  const packages = files.map(file =>
    `- ${packageInfo(file)} · ${file.filename}\n  - SHA-256: ${file.sha256}`,
  );
  const block = (text: string) => ["```", text, "```"].join("\n");
  return [
    `# VC Link V1 · ${g.client.name} 下载安装配置指引`,
    `[安装客户端](${g.client.site})。${safety}`,
    "## 直接连接 MCP",
    mcpPermissions, g.setup, g.client.snippetLabel + "（仅供参考，不含 Key）", block(g.snippet),
    g.verify, result, mcpError, mcpRemove,
    `## 使用 CLI · ${g.platform}（可代替 MCP）`,
    "先运行 vcl --help，已有客户端可以跳过安装。",
    hasCli ? g.install : "当前平台没有独立包。尚未安装 vcl 请改用 MCP。",
    g.cliSetup, block(g.base), g.credential,
    block(cliCommands), g.cliVerify, cliError, cliRemove,
    `## Skill · ${g.skill.title}（可选）`,
    "先接通 MCP 或 CLI。岗位包依赖基础包 vc-link，每个包包含同名目录下的 SKILL.md。",
    g.skillSetup, g.client.skills, g.skillVerify, skillError,
    "## 所选文件",
    "来源：VC Link 项目构建。仅从可信入口下载，请核对文件名、系统和校验值。没有匹配包时可直接使用 MCP。",
    ...packages,
  ].join("\n\n") + "\n";
}
