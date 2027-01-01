import { flushPromises, mount } from "@vue/test-utils";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { ref } from "vue";
import { copyText } from "../src/lib/clipboard";
import { createGuide, markdown, untrusted } from "../src/lib/integrations/guide";
import IntegrationsView from "../src/views/IntegrationsView.vue";

const trusted = ref(true);
vi.mock("../src/lib/trust", () => ({ get trustedEntry() { return trusted; } }));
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
    for (const expected of [guide.setup, guide.verify, guide.snippet, guide.base, guide.cliVerify, guide.skillVerify]) {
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
    expect(guide.setup).toBeNull();
    expect(guide.snippet).toBeNull();
    expect(guide.base).toBeNull();
    expect(markdown(guide, [])).toBe(untrusted);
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

  it("advances only after a successful copy and resets when switching client", async () => {
    const { page, button } = openPage();
    vi.mocked(copyText).mockResolvedValueOnce(false).mockResolvedValueOnce(true);
    await button("复制给 Codex").trigger("click");
    await flushPromises();
    expect(button("复制给 Codex").exists()).toBe(true);
    await button("复制给 Codex").trigger("click");
    await flushPromises();
    expect(button("复制 MCP 地址").exists()).toBe(true);
    expect(copyText).toHaveBeenCalledWith(expect.stringContaining(window.location.origin + "/mcp"));
    await button("Qoder").trigger("click");
    expect(button("复制给 Qoder").exists()).toBe(true);
    expect(page.text()).not.toContain("codex mcp add");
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

  it("keeps all four tabs readable without enabling configuration or downloads on untrusted entries", async () => {
    trusted.value = false;
    const { page, button } = openPage();
    expect(button("下载当前指引").attributes("disabled")).toBeDefined();
    for (const [tab, content] of [
      ["下载安装配置指引", "MCP 服务器"],
      ["MCP", "Streamable HTTP"],
      ["CLI", "vcl inbox --json"],
      ["Skill", "vc-link-dev"],
    ]) {
      await button(tab).trigger("click");
      expect(page.get('[role="tabpanel"]').text()).toContain(content);
      expect(page.text()).toContain(untrusted);
      expect(page.text()).not.toMatch(/VCL_API_KEY|复制给|\/mcp/);
      expect(page.text()).not.toContain(window.location.origin);
      expect(page.findAll("button").some(item => item.text().startsWith("复制"))).toBe(false);
      expect(page.find("a").exists()).toBe(false);
    }
    await page.get("select").setValue("qa");
    expect(page.text()).toContain("vc-link-qa");
    await button("MCP").trigger("click");
    await button("Qoder").trigger("click");
    expect(page.text()).toContain("添加自定义 MCP");
    await button("DeepSeek Harness").trigger("click");
    expect(page.text()).toContain("Settings");
    expect(copyText).not.toHaveBeenCalled();
    page.unmount();
  });
});
