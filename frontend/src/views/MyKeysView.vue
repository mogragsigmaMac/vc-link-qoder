<script setup lang="ts">
import { CopyOutlined, KeyOutlined } from "@ant-design/icons-vue";
import { Alert, Button, Skeleton } from "ant-design-vue";
import { computed } from "vue";
import { RouterLink } from "vue-router";
import { myKeys } from "../api/session";
import EmptyState from "../components/EmptyState.vue";
import ErrorNotice from "../components/ErrorNotice.vue";
import PageHeader from "../components/PageHeader.vue";
import StatusTag from "../components/StatusTag.vue";
import WorkPage from "../components/WorkPage.vue";
import { useKeyAccess } from "../composables/useKeyAccess";
import { useLoader } from "../composables/useLoader";
import { formatTime } from "../lib/format";
import { KEY_STATE, keyState, unavailableReason } from "../lib/keyState";
import { recoveryEnabled, trustedEntry } from "../lib/trust";
import { session } from "../state/session";

const { data, error, reload } = useLoader(myKeys);
const { pending, request } = useKeyAccess();
const currentId = computed(() => session.principal?.key_id);
const keys = computed(() => [...(data.value ?? [])].sort(
  (a, b) => Number(b.key_id === currentId.value) - Number(a.key_id === currentId.value),
));
</script>

<template>
  <WorkPage>
    <PageHeader
      title="我的 Key"
      description="按用途选择自己的 Key。复制后请在本机凭据设置中使用，不要粘贴到对话中。"
    >
      <template #actions>
        <RouterLink :to="{ name: 'integrations' }">
          查看 Agent 接入指引
        </RouterLink>
      </template>
    </PageHeader>
    <section
      class="personal"
      aria-label="个人 Key 列表"
    >
      <Alert
        v-if="!recoveryEnabled"
        show-icon
        type="warning"
        :message="trustedEntry ? '取回服务暂不可用，请联系管理员。' : '当前仅显示前缀，请从管理员提供的可信入口复制。'"
      />
      <ErrorNotice
        v-if="error"
        :error="error"
        :retry="reload"
      />
      <Skeleton v-else-if="data === null" />
      <EmptyState
        v-else-if="!keys.length"
        title="没有可用的 Key"
        description="请联系管理员签发个人 Key。"
      />
      <article
        v-for="key in keys"
        :key="key.key_id"
        :class="{ current: key.key_id === currentId }"
      >
        <div class="identity">
          <h2 class="section-title">
            <KeyOutlined aria-hidden="true" />
            {{ key.label || "个人 Key" }}
            <StatusTag v-bind="KEY_STATE[keyState(key)]" />
            <StatusTag
              v-if="key.key_id === currentId"
              label="当前登录"
              tone="info"
            />
          </h2>
          <code class="mono">vcl_{{ key.prefix }}_••••••</code>
          <p class="muted">
            {{ key.expires_at ? "到期时间 " + formatTime(key.expires_at) : "长期有效" }}
            · 最近使用 {{ key.last_used_at ? formatTime(key.last_used_at) : "暂无" }}
          </p>
        </div>
        <span
          v-if="unavailableReason(key)"
          class="muted"
        >{{ unavailableReason(key) }}</span>
        <Button
          v-else
          :type="key.key_id === currentId ? 'primary' : 'default'"
          :aria-label="key.key_id === currentId ? '复制我的 Key' : '复制 Key ' + key.prefix"
          :loading="pending === key.key_id"
          :disabled="pending !== null"
          @click="request(key, 'copy')"
        >
          <template #icon>
            <CopyOutlined aria-hidden="true" />
          </template>
          {{ key.key_id === currentId ? "复制我的 Key" : "复制 Key" }}
        </Button>
      </article>
      <p class="muted">
        旧 Key 没有可恢复的副本时，请联系管理员补发。怀疑泄露时立即联系管理员更换。
      </p>
    </section>
  </WorkPage>
</template>

<style scoped>
.personal,
.identity {
  display: grid;
  gap: var(--space-3);
  min-width: 0;
}

.personal {
  max-width: 880px;
}

.identity {
  gap: var(--space-2);
  overflow-wrap: anywhere;
}

article,
h2 {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--space-2);
}

article {
  justify-content: space-between;
  gap: var(--space-4);
  border: 1px solid var(--color-border);
  border-radius: var(--radius);
  padding: var(--space-5);
  background: var(--color-surface);
}

.current {
  border-color: var(--color-primary-border);
}

.muted {
  font-size: var(--font-sm);
}
</style>
