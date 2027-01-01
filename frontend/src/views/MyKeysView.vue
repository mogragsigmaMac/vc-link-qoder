<script setup lang="ts">
import { CopyOutlined, DownloadOutlined, KeyOutlined } from "@ant-design/icons-vue";
import { Alert, Button, Popconfirm, Skeleton } from "ant-design-vue";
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
      description="接入 Agent 时只提供本机 .key 文件路径，不要粘贴 Key 或上传文件。"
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
        type="info"
        :message="trustedEntry ? '取回服务暂不可用，可使用已保存的个人文件。' : '此处只显示前缀。已有个人文件可直接使用，下载或复制请使用管理员提供的可信入口。'"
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
        <div
          v-else
          class="actions"
        >
          <Button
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
          <Popconfirm
            v-if="key.user === session.principal?.user.name"
            :title="'下载 ' + key.prefix + ' 的明文 Key？仅保存在本机私有目录，不放入共享盘或代码仓库。'"
            ok-text="确认下载"
            cancel-text="取消"
            :disabled="pending !== null"
            @confirm="request(key, 'download')"
          >
            <Button
              :aria-label="'下载 .key 文件 ' + key.prefix"
              :disabled="pending !== null"
            >
              <template #icon>
                <DownloadOutlined aria-hidden="true" />
              </template>
              下载 .key 文件
            </Button>
          </Popconfirm>
        </div>
      </article>
      <p class="muted">
        文件为明文，请设为仅本人可读（macOS / Linux 权限 600）。旧 Key 无副本且本机文件已丢失时，请联系管理员补发。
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
.actions,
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
