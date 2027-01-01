<script setup lang="ts">
import { Alert, Button, Checkbox, InputPassword } from "ant-design-vue";
import { ref } from "vue";
import { useRoute, useRouter } from "vue-router";
import { ApiError } from "../api/client";
import FormField from "../components/FormField.vue";
import { describeError } from "../lib/errors";
import { trustedEntry } from "../lib/trust";
import { session, signIn } from "../state/session";

const route = useRoute();
const router = useRouter();
const apiKey = ref("");
const remember = ref(false);
const failure = ref<string | null>(null);
const busy = ref(false);

function explain(error: unknown): string {
  if (error instanceof ApiError) {
    if (error.code === "KEY_REVOKED") return "这把 Key 已被吊销，请联系超管重新签发。";
    if (error.code === "KEY_EXPIRED") return "这把 Key 已过期，请联系超管重新签发。";
    if (error.code === "USER_DISABLED") return "你的账号已被停用，请联系超管。";
    if (error.status === 401) return "Key 无效，请检查是否完整复制。";
  }
  return describeError(error).message;
}

/** Only paths inside the app, so a crafted link cannot send people to another site. */
function destination(): string {
  const { next } = route.query;
  return typeof next === "string" && /^\/(?![/\\])/.test(next) ? next : "/inbox";
}

async function submit(): Promise<void> {
  const key = apiKey.value.trim();
  if (busy.value) return;
  if (key === "") {
    failure.value = "请输入 API Key。";
    return;
  }
  busy.value = true;
  failure.value = null;
  try {
    await signIn(key, trustedEntry.value && remember.value);
    apiKey.value = "";
    await router.replace(destination());
  } catch (error) {
    failure.value = explain(error);
  } finally {
    busy.value = false;
  }
}
</script>

<template>
  <main class="login">
    <form
      novalidate
      @submit.prevent="submit"
    >
      <div class="brand">
        <img
          src="/favicon.svg"
          alt=""
          width="32"
          height="32"
        >
        <h1>登录 VC Link</h1>
      </div>
      <Alert
        v-if="session.notice !== null"
        type="warning"
        show-icon
        role="status"
        :message="session.notice"
      />
      <Alert
        v-if="!trustedEntry"
        show-icon
        type="warning"
        message="当前地址未启用安全接入"
        description="仅支持普通会话。请勿通过公网 HTTP 提交 Key，请向管理员获取受保护的入口。"
      />
      <FormField
        v-slot="{ id }"
        label="API Key"
        :hint="trustedEntry ? '请输入管理员签发给你的个人 Key。' : '仅在受保护的连接中使用个人 Key。'"
        :error="failure"
      >
        <InputPassword
          :id="id"
          v-model:value="apiKey"
          class="mono"
          size="large"
          placeholder="vcl_"
          autocomplete="off"
          autofocus
          :status="failure !== null ? 'error' : undefined"
        />
      </FormField>
      <Checkbox
        v-if="trustedEntry"
        v-model:checked="remember"
      >
        记住此设备 7 天
      </Checkbox>
      <Button
        type="primary"
        size="large"
        html-type="submit"
        block
        :loading="busy"
      >
        登录
      </Button>
      <details>
        <summary>忘记了 Key？</summary>
        <p class="muted">
          若其他设备仍登录，请前往“我的 Key”下载个人文件。否则请联系管理员核对身份后取回或补发。
          如果怀疑泄露，请先联系管理员更换。
        </p>
      </details>
    </form>
  </main>
</template>

<style scoped>
.login {
  display: grid;
  min-height: 100%;
  padding: var(--space-4);
  place-items: center;
}

form {
  display: grid;
  gap: var(--space-5);
  width: min(400px, 100%);
  padding: var(--space-8);
  border: 1px solid var(--color-border);
  border-radius: var(--radius);
  background: var(--color-surface);
}

.brand {
  display: flex;
  align-items: center;
  gap: var(--space-3);
}

summary {
  cursor: pointer;
  color: var(--color-primary);
  font-size: var(--font-sm);
}

details p {
  margin-top: var(--space-2);
  font-size: var(--font-sm);
}

h1 {
  font-size: var(--font-xl);
  font-weight: 600;
}
</style>
