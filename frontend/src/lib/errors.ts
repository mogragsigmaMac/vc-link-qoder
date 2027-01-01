import { ApiError } from "../api/client";
import type { ErrorCode } from "../api/types";

const MESSAGE: Partial<Record<ErrorCode, string>> = {
  UNAUTHENTICATED: "登录已失效，请重新登录。",
  KEY_REVOKED: "这把 Key 已被吊销。",
  KEY_EXPIRED: "这把 Key 已过期。",
  KEY_NOT_RECOVERABLE: "没有可恢复的副本，请联系管理员补发。",
  KEY_RECOVERY_UNAVAILABLE: "Key 暂时无法取回，请联系管理员检查服务配置。",
  USER_DISABLED: "该用户已停用。",
  FORBIDDEN: "当前角色没有执行此操作的权限。",
  CSRF_REJECTED: "请求来源校验未通过，请从 VC Link 页面重试。",
  NOT_FOUND: "没有找到对应的条目。",
  CONFLICT: "与现有数据冲突。",
  VERSION_CONFLICT: "条目已被他人更新。",
  AMBIGUOUS_REF: "名称匹配到多个条目，请改用编号。",
  LAST_ADMIN_KEY: "这是最后一个启用超管的最后一把有效 Key，不能吊销。请先签发另一把超管 Key。",
  LAST_ADMIN: "这是最后一个启用的超管，不能停用或更改角色。请先设置另一位超管。",
  INVALID_STATE: "当前状态不允许此操作，请刷新后重试。",
  PROJECT_ARCHIVED: "项目已归档，只能查看。",
  GATE_NOT_SATISFIED: "下游门槛尚未满足，不能标记为已修复。",
  EVIDENCE_REQUIRED: "缺少证据，请至少上传一个文件。",
  TARGET_KIND_MISMATCH: "所选目标的类型与问题类别不符。",
  PAYLOAD_TOO_LARGE: "文件过大。",
  DATABASE_UNAVAILABLE: "数据库暂时不可用，请稍后重试。",
};

/** One sentence for the person, then the server's own wording when it adds detail. */
export function describeError(error: unknown): { message: string; detail: string | null } {
  if (!(error instanceof ApiError)) {
    return { message: "页面出现异常，请刷新后重试。", detail: String(error) };
  }
  if (error.status === 0) return { message: "无法连接服务器，请检查网络后重试。", detail: null };
  if (error.status === 413) return { message: "文件过大。", detail: error.body?.message ?? null };
  const known = error.code === null ? undefined : MESSAGE[error.code];
  if (known !== undefined) return { message: known, detail: error.body?.message ?? null };
  if (error.body !== null) return { message: "提交的内容未通过校验。", detail: error.body.message };
  return { message: `服务器返回异常（HTTP ${error.status}），请稍后重试。`, detail: null };
}
