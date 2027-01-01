<script setup lang="ts">
import { DownloadOutlined } from "@ant-design/icons-vue";
import { computed } from "vue";
import type { Bundle } from "../../lib/bundles";
import { packageInfo } from "../../lib/integrations/guide";
import { trustedEntry } from "../../lib/trust";

const props = defineProps<{ file: Bundle }>();
const checksum = computed(() => props.file.platform === "Windows"
  ? `Get-FileHash "${props.file.filename}" -Algorithm SHA256`
  : `shasum -a 256 "${props.file.filename}"`);
</script>

<template>
  <div class="bundle">
    <div class="actions">
      <div>
        <strong>{{ packageInfo(file) }}</strong>
        <p class="muted">
          <template v-if="file.kind === 'cli'">
            {{ file.platform }} · {{ file.arch }} ·
          </template>
          {{ file.filename }}
        </p>
      </div>
      <a
        v-if="trustedEntry"
        :href="file.url"
        :download="file.filename"
      >
        <DownloadOutlined aria-hidden="true" />
        下载 {{ file.name }}
        {{ file.kind === "cli" ? file.arch : "ZIP" }}
      </a>
    </div>
    <details>
      <summary>发布信息与校验</summary>
      <p>来源：VC Link 项目构建。请核对下载文件和可信发布记录。校验不符或版本不兼容时，停止安装，改用 MCP。</p>
      <p class="mono">
        SHA-256: {{ file.sha256 }}
      </p>
      <p
        v-if="file.kind === 'cli'"
        class="mono"
      >
        {{ checksum }}
      </p>
    </details>
    <slot />
  </div>
</template>

<style scoped>
.bundle {
  display: grid;
  gap: var(--space-2);
  padding: var(--space-4);
  background: var(--color-surface-muted);
  border: 1px solid var(--color-border);
  border-radius: var(--radius);
  overflow-wrap: anywhere;
}

.actions {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-2);
  align-items: center;
  justify-content: space-between;
}

.actions p,
details {
  font-size: var(--font-sm);
}

a {
  padding: var(--space-1) var(--space-3);
  color: var(--color-surface);
  background: var(--color-primary);
  border: 1px solid var(--color-primary);
  border-radius: var(--radius);
}

a:hover {
  background: var(--color-primary-hover);
  text-decoration: none;
}

summary {
  cursor: pointer;
  color: var(--color-primary);
}

details p {
  margin-top: var(--space-2);
}
</style>
