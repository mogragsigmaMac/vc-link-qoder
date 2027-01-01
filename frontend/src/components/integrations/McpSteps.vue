<script setup lang="ts">
import { ArrowRightOutlined } from "@ant-design/icons-vue";
import { nextTick, ref } from "vue";
import { mcpError, mcpPermissions, mcpRemove, result, type Guide } from "../../lib/integrations/guide";
import GuideText from "./GuideText.vue";
import SetupPrompt from "./SetupPrompt.vue";

defineProps<{ guide: Guide; manual: boolean }>();
defineEmits<{ skills: [] }>();
const verify = ref<HTMLDetailsElement | null>(null);

async function showVerification() {
  if (!verify.value) return;
  verify.value.open = true;
  await nextTick();
  verify.value?.querySelector("button")?.focus();
}
</script>

<template>
  <section class="steps">
    <template v-if="manual">
      <h2>MCP 能做什么？</h2>
      <p>用 Streamable HTTP 直连 VC Link，查询待办、任务上下文和版本差异，无需在本机部署服务端。{{ mcpPermissions }}</p>
    </template>
    <div class="line">
      <h2>{{ guide.client.name }} 配置提示词</h2>
      <a
        :href="guide.client.site"
        target="_blank"
        rel="noopener noreferrer"
      >安装 {{ guide.client.name }} ↗</a>
    </div>
    <SetupPrompt
      :client="guide.client.name"
      :text="guide.setup"
    >
      <button
        type="button"
        class="plain-button"
        @click="showVerification"
      >
        我已配置，直接验证 <ArrowRightOutlined aria-hidden="true" />
      </button>
    </SetupPrompt>
    <details v-if="manual && guide.url && guide.snippet">
      <summary>手动配置参考 · {{ guide.client.snippetLabel }}</summary>
      <GuideText
        code
        :text="guide.url"
        label="复制 MCP 地址"
      />
      <p>以下示例不含个人 Key。{{ guide.client.setupHint }}</p>
      <GuideText
        code
        :text="guide.snippet"
        label="复制配置"
      />
      <a
        :href="guide.client.docs"
        target="_blank"
        rel="noopener noreferrer"
      >官方配置说明 ↗</a>
    </details>
    <details ref="verify">
      <summary>验证身份和待办</summary>
      <GuideText
        prompt
        :text="guide.verify"
        label="复制验证语"
      >
        <button
          type="button"
          class="plain-button"
          @click="$emit('skills')"
        >
          按需安装 Skill <ArrowRightOutlined aria-hidden="true" />
        </button>
      </GuideText>
      <p>{{ result }}</p>
    </details>
    <details>
      <summary>排查或移除连接</summary>
      <p>{{ mcpError }}</p>
      <p>{{ mcpRemove }}</p>
    </details>
  </section>
</template>

<style scoped>
.steps {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  gap: var(--space-4);
}

.line {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--space-2);
  justify-content: space-between;
}

h2 {
  font-size: var(--font-lg);
  font-weight: 600;
}

a, summary {
  font-size: var(--font-sm);
}

summary {
  cursor: pointer;
  color: var(--color-primary);
}

details > * + * {
  margin-top: var(--space-3);
}
</style>
