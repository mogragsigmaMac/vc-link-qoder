import type { ApiKey } from "../api/types";
import { isPast } from "./format";
import type { Tone } from "./labels";
import { recoveryEnabled, trustedEntry } from "./trust";

export type KeyState = "valid" | "expired" | "revoked";
export const KEY_STATE: Record<KeyState, { label: string; tone: Tone }> = {
  valid: { label: "有效", tone: "success" },
  expired: { label: "已过期", tone: "neutral" },
  revoked: { label: "已吊销", tone: "neutral" },
};

export function keyState(key: ApiKey): KeyState {
  if (key.revoked_at !== null) return "revoked";
  return key.expires_at !== null && isPast(key.expires_at) ? "expired" : "valid";
}

export function unavailableReason(key: ApiKey): string | null {
  const state = keyState(key);
  if (state !== "valid") return KEY_STATE[state].label;
  if (!key.recoverable) return "无可恢复副本";
  if (!trustedEntry.value) return "请使用可信入口";
  if (!recoveryEnabled.value) return "暂不可取";
  return null;
}

export function downloadUnavailable(key: ApiKey): string | null {
  const state = keyState(key);
  if (state !== "valid") return KEY_STATE[state].label;
  if (key.personal_file) return null;
  if (key.personal_file === false && !key.recoverable) return "用这把 Key 重新登录一次即可下载";
  return unavailableReason(key);
}
