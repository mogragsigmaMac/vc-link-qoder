import { computed, reactive, readonly } from "vue";
import { ApiError, setSessionEndListener } from "../api/client";
import * as api from "../api/session";
import type { Principal, Role } from "../api/types";

interface SessionState {
  principal: Principal | null;
  /** Why the last session ended. Shown on the login page. */
  notice: string | null;
}

const state = reactive<SessionState>({ principal: null, notice: null });
let restored = false;
let leave: () => void = () => undefined;

export const session = readonly(state);

/** The signed-in person's role. Only pages behind the login guard read it. */
export const role = computed<Role>(() => {
  if (state.principal === null) throw new Error("no signed-in user");
  return state.principal.role;
});

function endReason(error: ApiError): string {
  if (error.code === "KEY_REVOKED") {
    return "登录使用的 Key 已被吊销，会话已立即失效。请使用新的 Key 登录，或联系超管重新签发。";
  }
  if (error.code === "KEY_EXPIRED") return "登录使用的 Key 已过期。请联系超管签发新的 Key。";
  if (error.code === "USER_DISABLED") return "你的账号已被停用，请联系超管。";
  return "登录会话已过期，请重新输入 Key 登录。";
}

function end(error: ApiError): void {
  const hadSession = state.principal !== null;
  // A first visit has no session to lose. A dead key is worth explaining either way.
  if (hadSession || error.code !== "UNAUTHENTICATED") state.notice = endReason(error);
  state.principal = null;
  if (hadSession) leave();
}

/** `onLeave` runs once when a live session is refused, to move the person to the login page. */
export function watchSessionEnd(onLeave: () => void): void {
  leave = onLeave;
  setSessionEndListener(end);
}

/** Pick up the cookie session after a page load. Resolves to whether someone is signed in. */
export async function restoreSession(): Promise<boolean> {
  if (!restored) {
    try {
      state.principal = await api.whoami();
    } catch (error) {
      if (!(error instanceof ApiError)) throw error;
      if (error.code === "USER_DISABLED") end(error);
      // Offline or a server fault says nothing about the session, so ask again next time.
      else if (error.status !== 401) {
        state.notice = "暂时无法连接服务器，请稍后重试。";
        return false;
      }
    }
    restored = true;
  }
  return state.principal !== null;
}

/** Reload role and projects after they may have changed. */
export async function refreshPrincipal(): Promise<void> {
  state.principal = await api.whoami();
}

/** A 403 can mean this account was disabled, or that a user named in the request is. Ask. */
export async function confirmAccount(): Promise<void> {
  try {
    await refreshPrincipal();
  } catch (error) {
    if (error instanceof ApiError && error.code === "USER_DISABLED") end(error);
  }
}

export async function signIn(apiKey: string, rememberDevice = false): Promise<void> {
  await api.login(apiKey, rememberDevice);
  state.principal = await api.whoami();
  state.notice = null;
  restored = true;
}

export async function signOut(): Promise<void> {
  try {
    await api.logout();
  } catch (error) {
    if (!(error instanceof ApiError) || error.status !== 401) throw error;
  }
  state.principal = null;
  state.notice = null;
}
