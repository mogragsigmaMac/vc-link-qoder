import { beforeEach, describe, expect, it, vi } from "vitest";

const PRINCIPAL = { user: { name: "李娜" }, role: "pm", projects: [], channel: "web" };
const refusal = (code: string) =>
  Response.json({ error: { code, message: code, hint: null, details: {} } }, { status: 401 });

/** Fresh modules, so no test inherits another one's session. */
async function load(respond: (path: string) => Response) {
  vi.resetModules();
  vi.stubGlobal(
    "fetch",
    vi.fn(async (request: Request) => respond(new URL(request.url).pathname)),
  );
  const state = await import("../src/state/session");
  const { http, unwrap } = await import("../src/api/client");
  const onLeave = vi.fn();
  state.watchSessionEnd(onLeave);
  return { ...state, onLeave, act: () => unwrap(http.GET("/api/v1/inbox")) };
}

describe("session", () => {
  beforeEach(() => vi.unstubAllGlobals());

  it.each([
    ["KEY_REVOKED", "已被吊销"],
    ["KEY_EXPIRED", "已过期"],
    ["UNAUTHENTICATED", "登录会话已过期"],
  ])("ends on a 401 %s and says why", async (code, reason) => {
    const { session, restoreSession, act, onLeave } = await load((path) =>
      path.endsWith("/whoami") ? Response.json(PRINCIPAL) : refusal(code),
    );
    expect(await restoreSession()).toBe(true);

    await expect(act()).rejects.toMatchObject({ status: 401, code });

    expect(session.principal).toBeNull();
    expect(session.notice).toContain(reason);
    expect(onLeave).toHaveBeenCalledOnce();
  });

  it("does not claim a session expired on a first visit", async () => {
    const { session, restoreSession, onLeave } = await load(() => refusal("UNAUTHENTICATED"));
    expect(await restoreSession()).toBe(false);
    expect(session.notice).toBeNull();
    expect(onLeave).not.toHaveBeenCalled();
  });

  it("leaves a refused login to the login form", async () => {
    const { session, signIn, onLeave } = await load(() => refusal("UNAUTHENTICATED"));
    await expect(signIn("vcl_wrong")).rejects.toMatchObject({ status: 401 });
    expect(session.notice).toBeNull();
    expect(onLeave).not.toHaveBeenCalled();
  });

  it("keeps the active session when logout cannot reach the server", async () => {
    const { session, restoreSession, signOut, onLeave } = await load((path) =>
      path.endsWith("/whoami") ? Response.json(PRINCIPAL) : new Response(null, { status: 502 }),
    );
    expect(await restoreSession()).toBe(true);
    await expect(signOut()).rejects.toMatchObject({ status: 502 });
    expect(session.principal).toEqual(PRINCIPAL);
    expect(onLeave).not.toHaveBeenCalled();
  });

  it("asks again after a server fault instead of treating it as signed out", async () => {
    let up = false;
    const { session, restoreSession } = await load(() =>
      up ? Response.json(PRINCIPAL) : new Response("bad gateway", { status: 502 }),
    );
    expect(await restoreSession()).toBe(false);
    expect(session.notice).toContain("无法连接服务器");
    up = true;
    expect(await restoreSession()).toBe(true);
  });
});
