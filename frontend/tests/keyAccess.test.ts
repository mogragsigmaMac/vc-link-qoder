import { mount } from "@vue/test-utils";
import { defineComponent, h } from "vue";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { downloadKey, retrieveKey } from "../src/api/session";
import type { ApiKey } from "../src/api/types";
import { useKeyAccess } from "../src/composables/useKeyAccess";
import { trustedEntry } from "../src/lib/trust";
import { toast } from "../src/lib/toast";

vi.mock("../src/api/session", () => ({ retrieveKey: vi.fn(), downloadKey: vi.fn() }));
vi.mock("../src/lib/toast", () => ({ toast: { error: vi.fn(), success: vi.fn() } }));
vi.mock("../src/lib/trust", () => ({ trustedEntry: { value: true }, recoveryEnabled: { value: true } }));
vi.mock("../src/state/session", () => ({ session: { principal: { key_id: "current", user: { name: "测试" } } } }));

const key: ApiKey = {
  key_id: "current", prefix: "12345678", label: "办公", user: "测试", role: "dev",
  expires_at: null, revoked_at: null, last_used_at: null, last_channel: null, recoverable: true,
};

const host = defineComponent({
  setup() {
    const access = useKeyAccess();
    return { ...access };
  },
  render() {
    return h("div", this.visible?.value ?? "");
  },
});

describe("Key retrieval", () => {
  const writeText = vi.fn();
  beforeEach(() => {
    vi.useFakeTimers();
    vi.stubGlobal("navigator", { clipboard: { writeText } });
    vi.mocked(retrieveKey).mockResolvedValue("test-value");
  });
  afterEach(() => {
    vi.useRealTimers();
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
    vi.resetAllMocks();
  });

  it("never renders a refused copy and allows a retry", async () => {
    const page = mount(host);
    writeText.mockRejectedValueOnce(new Error("denied"));
    await page.vm.request(key, "copy");
    expect(toast.error).toHaveBeenCalledWith(expect.stringContaining("剪贴板"));
    expect(toast.success).not.toHaveBeenCalled();
    expect(page.text()).toBe("");
    await page.vm.request(key, "copy");
    expect(writeText).toHaveBeenLastCalledWith("test-value");
    expect(toast.success).toHaveBeenCalledOnce();
    expect(page.text()).toBe("");
    page.unmount();
  });

  it("removes a displayed value on timeout or when leaving the page", async () => {
    const page = mount(host);
    await page.vm.request(key, "view");
    expect(page.text()).toBe("test-value");
    await vi.advanceTimersByTimeAsync(30000);
    expect(page.text()).toBe("");
    await page.vm.request(key, "view");
    window.dispatchEvent(new Event("pagehide"));
    await page.vm.$nextTick();
    expect(page.text()).toBe("");
    page.unmount();
  });

  it("discards a late result if the user switched tabs", async () => {
    const page = mount(host);
    const action = page.vm.request(key, "copy");
    document.dispatchEvent(new Event("visibilitychange"));
    await action;
    expect(writeText).not.toHaveBeenCalled();
    expect(toast.success).not.toHaveBeenCalled();
    page.unmount();
  });

  it("refuses other owners, inactive keys and unavailable files before requesting a download", async () => {
    const page = mount(host);
    await page.vm.request({ ...key, user: "别人" }, "download");
    await page.vm.request({ ...key, recoverable: false }, "download");
    await page.vm.request({ ...key, expires_at: "2001-01-01T00:00:00Z" }, "download");
    await page.vm.request({ ...key, revoked_at: new Date().toISOString() }, "download");
    Object.assign(trustedEntry, { value: false });
    try {
      await page.vm.request(key, "download");
      await page.vm.request({ ...key, personal_file: false, recoverable: false }, "download");
      await page.vm.request({ ...key, personal_file: true, user: "别人" }, "download");
      await page.vm.request({ ...key, personal_file: true, revoked_at: "2025-01-01" }, "download");
    } finally {
      Object.assign(trustedEntry, { value: true });
    }
    expect(retrieveKey).not.toHaveBeenCalled();
    expect(downloadKey).not.toHaveBeenCalled();
    page.unmount();
  });

  it("saves only the selected original without rendering or copying it, then revokes the URL", async () => {
    const page = mount(host);
    const createObjectURL = vi.fn().mockReturnValue("blob:test");
    const revokeObjectURL = vi.fn();
    vi.stubGlobal("URL", { createObjectURL, revokeObjectURL });
    const click = vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => {});
    vi.mocked(downloadKey).mockResolvedValue("vcl_12345678_synthetic");
    const late = page.vm.request(key, "download");
    window.dispatchEvent(new Event("pagehide"));
    await late;
    expect(createObjectURL).not.toHaveBeenCalled();
    await page.vm.request({ ...key, prefix: "87654321" }, "download");
    expect(createObjectURL).not.toHaveBeenCalled();
    Object.assign(trustedEntry, { value: false });
    try {
      await page.vm.request({ ...key, personal_file: true, recoverable: false }, "download");
    } finally {
      Object.assign(trustedEntry, { value: true });
    }
    expect(retrieveKey).not.toHaveBeenCalled();
    expect(click).toHaveBeenCalledOnce();
    expect(click.mock.instances[0]).toHaveProperty("download", "vc-link-12345678.key");
    expect(createObjectURL).toHaveBeenCalledWith(expect.any(Blob));
    expect(writeText).not.toHaveBeenCalled();
    expect(page.text()).toBe("");
    await vi.advanceTimersByTimeAsync(1000);
    expect(revokeObjectURL).toHaveBeenCalledWith("blob:test");
    page.unmount();
  });

  it("never requests the original for a legacy or revoked key", async () => {
    const page = mount(host);
    await page.vm.request({ ...key, recoverable: false }, "copy");
    expect(toast.error).toHaveBeenCalledWith("无可恢复副本");
    await page.vm.request({ ...key, revoked_at: new Date().toISOString() }, "view");
    expect(retrieveKey).not.toHaveBeenCalled();
    page.unmount();
  });
});
