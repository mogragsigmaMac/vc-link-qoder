import { onBeforeUnmount, onMounted, ref, watch } from "vue";
import { ApiError } from "../api/client";
import { downloadKey, retrieveKey } from "../api/session";
import type { ApiKey } from "../api/types";
import { describeError } from "../lib/errors";
import { downloadUnavailable, unavailableReason } from "../lib/keyState";
import { toast } from "../lib/toast";
import { confirmAccount, session } from "../state/session";

function savePersonalKey(prefix: string, value: string) {
  const link = document.createElement("a");
  link.download = `vc-link-${prefix}.key`;
  const url = URL.createObjectURL(new Blob([value], { type: "text/plain;charset=utf-8" }));
  try {
    link.href = url;
    link.click();
  } finally {
    window.setTimeout(() => URL.revokeObjectURL(url), 1000);
  }
}

export function useKeyAccess() {
  const pending = ref<string | null>(null);
  const visible = ref<{ user: string; prefix: string; value: string } | null>(null);
  let timer: number | undefined;
  let current: AbortController | undefined;

  function clear() {
    current?.abort();
    current = undefined;
    window.clearTimeout(timer);
    visible.value = null;
    pending.value = null;
  }

  async function request(key: ApiKey, action: "copy" | "view" | "download") {
    const principal = session.principal;
    if (pending.value || !principal || document.hidden) return;
    if (action === "download" && key.user !== principal.user.name) return toast.error("只能下载本人的 Key。");
    const reason = action === "download" ? downloadUnavailable(key) : unavailableReason(key);
    if (reason) return toast.error(reason);
    clear();
    const controller = new AbortController();
    current = controller;
    pending.value = key.key_id;
    try {
      const fetchValue = action === "download" ? downloadKey : retrieveKey;
      const value = await fetchValue(key.key_id, controller.signal);
      if (controller.signal.aborted || document.hidden || session.principal !== principal) return;
      if (action === "download") {
        if (downloadUnavailable(key) || key.user !== principal.user.name ||
          !/^[a-zA-Z0-9]{8}$/.test(key.prefix) || !value.startsWith(`vcl_${key.prefix}_`)) {
          return toast.error("无法核对当前 Key，请刷新后重试。");
        }
        savePersonalKey(key.prefix, value);
        toast.success("已请求下载，请确认文件保存在本机私有目录，并设为仅本人可读。");
      } else if (action === "view") {
        visible.value = { user: key.user, prefix: key.prefix, value };
        timer = window.setTimeout(clear, 30000);
      } else {
        await navigator.clipboard.writeText(value);
        if (!controller.signal.aborted) toast.success("已复制，请勿将 Key 发到对话中。");
      }
    } catch (error) {
      if (controller.signal.aborted) return;
      if (error instanceof ApiError) {
        if (error.code === "USER_DISABLED") await confirmAccount();
        if (!controller.signal.aborted && error.status !== 401) toast.error(describeError(error).message);
      } else if (action === "download") {
        toast.error("未能发起下载，请检查浏览器的下载权限。");
      } else {
        toast.error("浏览器未允许复制。请检查剪贴板权限后重试。");
      }
    } finally {
      if (current === controller) pending.value = null;
    }
  }

  watch(() => session.principal?.key_id, clear);
  onMounted(() => {
    document.addEventListener("visibilitychange", clear);
    window.addEventListener("pagehide", clear);
  });
  onBeforeUnmount(() => {
    clear();
    document.removeEventListener("visibilitychange", clear);
    window.removeEventListener("pagehide", clear);
  });
  return { pending, visible, request, clear };
}
