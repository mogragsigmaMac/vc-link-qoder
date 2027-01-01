import { http, unwrap } from "./client";
import type { ApiKey, Inbox, Person, Principal } from "./types";

export const login = (apiKey: string, rememberDevice = false) =>
  unwrap(http.POST("/api/v1/auth/login", { body: { api_key: apiKey, remember_device: rememberDevice } }));

export const capabilities = () =>
  unwrap(http.GET("/api/v1/web/capabilities", { cache: "no-store", signal: AbortSignal.timeout(5000) }));

export const myKeys = async (): Promise<ApiKey[]> =>
  (await unwrap(http.GET("/api/v1/web/keys", { cache: "no-store" }))).keys;

export const downloadKey = (keyId: string, signal: AbortSignal): Promise<string> =>
  unwrap(http.POST("/api/v1/web/keys/{key_id}/download", {
    params: { path: { key_id: keyId } },
    cache: "no-store",
    parseAs: "text",
    signal,
  }));

export const retrieveKey = async (keyId: string, signal: AbortSignal) =>
  (await unwrap(http.POST("/api/v1/web/keys/{key_id}/reveal", {
    params: { path: { key_id: keyId } },
    cache: "no-store",
    signal,
  }))).api_key;

export const logout = () => unwrap(http.POST("/api/v1/auth/logout"));

export const whoami = (): Promise<Principal> => unwrap(http.GET("/api/v1/auth/whoami"));

export const fetchInbox = (): Promise<Inbox> => unwrap(http.GET("/api/v1/inbox"));

export const listPeople = async (project: string): Promise<Person[]> =>
  (await unwrap(http.GET("/api/v1/projects/people", { params: { query: { project } } }))).people;
