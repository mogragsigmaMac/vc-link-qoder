import { flushPromises, mount } from "@vue/test-utils";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { ref } from "vue";
import { copyText } from "../src/lib/clipboard";
import { createGuide, markdown, pathPlaceholder } from "../src/lib/integrations/guide";
import IntegrationsView from "../src/views/IntegrationsView.vue";

const trusted = ref(true);
vi.mock("../src/lib/trust", () => ({ get trustedEntry() { return trusted; }, get recoveryEnabled() { return trusted; } }));
vi.mock("../src/lib/bundles", () => ({ bundles: [], skillSource: {} }));
vi.mock("../src/lib/clipboard", () => ({ copyText: vi.fn() }));
vi.mock("../src/lib/toast", () => ({ toast: { success: vi.fn(), info: vi.fn() } }));
vi.mock("../src/state/session", () => ({ session: { principal: { role: "dev" } } }));

const origin = "https://example.test:4000";

describe("Agent guide", () => {
  it("separates MCP endpoints, root URLs and client-specific credential handling", () => {
    const codex = createGuide("codex", "macOS", "admin", origin);
    const qoder = createGuide("qoder", "Windows", "qa", origin);
    const dsh = createGuide("dsh", "macOS", "dev", origin);
    expect(codex.snippet).toBe("codex mcp add vc-link --url https://example.test:4000/mcp --bearer-token-env-var VCL_API_KEY");
    expect(codex.base).toBe("export VCL_BASE_URL='https://example.test:4000'");
    expect(codex.credential).toContain("0600");
    expect(JSON.parse(qoder.snippet ?? "")).toEqual({
      mcpServers: { "vc-link": { type: "http", url: origin + "/mcp" } },
    });
    expect(qoder.base).toBe("$env:VCL_BASE_URL = 'https://example.test:4000'");
    expect(qoder.credential).not.toContain("credentials");
    expect(dsh.snippet).toContain("- insert:\n    - id: mcp-vc-link");
    expect(dsh.snippet).toContain("@deepseek-ai/dsh-mcp-client");
    expect(dsh.snippet).toContain("process.env.VCL_API_KEY");
    expect(dsh.snippet).toContain("transport: streamable-http");
    expect(codex.skill.name).toBe("vc-link");
  });

  it("uses the selected client and role for a self-contained, read-only guide", () => {
    const guide = createGuide("qoder", "Windows", "pm", origin);
    const text = markdown(guide, []);
    for (const expected of [guide.setup, guide.verify, guide.snippet, guide.base, guide.cliSetup, guide.cliVerify, guide.skillSetup, guide.skillVerify]) {
      expect(text).toContain(expected);
    }
    expect(text).toContain("vc-link-pm");
    expect(text).not.toMatch(/vcl evidence upload|Codex|Harness|vc-link-dev/);
    expect(guide.verify).toContain("whoami");
    expect(guide.verify).toContain("my_inbox");
    expect(guide.verify).toContain("不要修改");
  });

  it("never generates address-bearing content without a trusted origin", () => {
    const guide = createGuide("codex", "macOS", "pm", null);
    for (const prompt of [guide.setup, guide.cliSetup]) {
      expect(prompt.split(pathPlaceholder)).toHaveLength(2);
      expect(prompt).toContain("先问我");
      expect(prompt).not.toMatch(/https?:|vcl_[a-z0-9]{8}_/i);
    }
    expect(guide.snippet).toBeNull();
    expect(guide.base).toBeNull();
    expect(markdown(guide, [])).toBe("");
  });
});

function openPage() {
  const page = mount(IntegrationsView, { global: { stubs: { RouterLink: true } } });
  const button = (name: string) => {
    const match = page.findAll("button").find(item => item.text() === name && item.isVisible());
    if (!match) throw Error("Missing button: " + name);
    return match;
  };
  return { page, button };
}

describe("Agent onboarding", () => {
  beforeEach(() => {
    trusted.value = true;
    vi.mocked(copyText).mockReset();
  });

  it("keeps the prompt available on copy failure and switches client without stale configuration", async () => {
    const { page, button } = openPage();
    vi.mocked(copyText).mockResolvedValueOnce(false).mockResolvedValueOnce(true);
    await button("复制给 Codex").trigger("click");
    await flushPromises();
    expect(button("复制给 Codex").exists()).toBe(true);
    await button("复制给 Codex").trigger("click");
    await flushPromises();
    expect(copyText).toHaveBeenCalledTimes(2);
    expect(copyText).toHaveBeenCalledWith(expect.stringContaining(window.location.origin + "/mcp"));
    await button("Qoder").trigger("click");
    expect(button("复制给 Qoder").exists()).toBe(true);
    expect(page.text()).not.toContain("codex mcp add");
    await button("MCP").trigger("click");
    await page.get("summary").trigger("click");
    expect(button("复制 MCP 地址").exists()).toBe(true);
    page.unmount();
  });

  it("suggests the signed-in role and provides alternatives instead of fake downloads", async () => {
    const { page, button } = openPage();
    await button("CLI").trigger("click");
    await button("Windows").trigger("click");
    expect(page.text()).toContain("当前没有 Windows 独立安装包");
    expect(button("改用 MCP 连接").exists()).toBe(true);
    await button("Skill").trigger("click");
    expect(page.text()).toContain("vc-link-dev 暂未发布");
    await page.get("select").setValue("qa");
    expect(page.text()).toContain("vc-link-qa 暂未发布");
    expect(page.find("a[download]").exists()).toBe(false);
    page.unmount();
  });

  it("copies only neutral prompts on public entries, including client and role changes", async () => {
    trusted.value = false;
    const { page, button } = openPage();
    vi.mocked(copyText).mockResolvedValue(true);
    const check = async (label: string, expected: string) => {
      await button(label).trigger("click");
      await flushPromises();
      const prompt = vi.mocked(copyText).mock.lastCall?.[0] ?? "";
      expect(prompt).toContain(expected);
      expect(prompt).not.toMatch(/https?:|vcl_[a-z0-9]{8}_/i);
      expect(page.text()).not.toMatch(/HTTPS|预览模式|下载当前指引|复制 MCP 地址|Settings|设置 →/);
      expect(page.text()).not.toContain(window.location.origin);
      expect(page.find('[role="alert"],a[download]').exists()).toBe(false);
      return prompt;
    };
    for (const [agent, term] of [["Codex", "codex mcp add"], ["Qoder", "连接器"], ["DeepSeek Harness", "自定义 profile"]]) {
      await button(agent).trigger("click");
      const prompt = await check("复制给 " + agent, term);
      expect(prompt.split("\n")[0]).toContain(pathPlaceholder);
      expect(prompt).toContain(agent);
      expect(prompt).toContain("whoami 和 my_inbox");
    }
    await button("MCP").trigger("click");
    await check("复制给 DeepSeek Harness", "Streamable HTTP");
    await button("CLI").trigger("click");
    await button("Windows").trigger("click");
    const cli = await check("复制给 DeepSeek Harness", "vcl inbox --json");
    expect(cli).toContain("Windows");
    expect(cli).toContain(pathPlaceholder);
    expect(page.text()).not.toContain("复制只读命令");
    await button("Skill").trigger("click");
    await page.get("select").setValue("qa");
    const skill = await check("复制 Skill 安装提示词", "vc-link-qa");
    expect(skill).not.toContain(pathPlaceholder);
    expect(skill).not.toContain("vc-link-dev");
    page.unmount();
  });
});
