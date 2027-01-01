<script setup lang="ts">
import { CopyOutlined } from "@ant-design/icons-vue";
import { Button } from "ant-design-vue";
import { ref } from "vue";
import { copyText } from "../../lib/clipboard";
import { toast } from "../../lib/toast";
import { trustedEntry } from "../../lib/trust";

const props = defineProps<{ text: string; label: string; code?: boolean; prompt?: boolean }>();
const content = ref<HTMLElement | null>(null);

async function copy(): Promise<void> {
  if (!trustedEntry.value && !props.prompt) return;
  const text = props.text;
  const copied = await copyText(text).catch(() => false);
  if (!content.value || props.text !== text) return;
  if (copied) {
    toast.success(props.prompt ? "提示词已复制，请粘贴到本地 Agent。" : "已复制");
  } else {
    window.getSelection()?.selectAllChildren(content.value);
    toast.info("浏览器拒绝复制，请手动复制选中的文字。");
  }
}
</script>

<template>
  <div
    class="instruction"
    :class="{ prompt }"
  >
    <div
      ref="content"
      class="content"
      :class="{ mono: code }"
    >
      {{ text }}
    </div>
    <div
      v-if="prompt || trustedEntry || $slots.default"
      class="buttons"
    >
      <Button
        v-if="prompt || trustedEntry"
        :type="code ? 'default' : 'primary'"
        @click="copy"
      >
        <template #icon>
          <CopyOutlined aria-hidden="true" />
        </template>
        {{ label }}
      </Button>
      <slot />
    </div>
  </div>
</template>

<style scoped>
.instruction {
  display: flex;
  flex-direction: column;
  gap: var(--space-3);
}

.prompt .buttons {
  order: -1;
}

.content {
  padding: var(--space-3) var(--space-4);
  border: 1px solid var(--color-border);
  border-radius: var(--radius);
  background: var(--color-surface-muted);
  white-space: pre-wrap;
  overflow-wrap: anywhere;
  line-height: 1.75;
}

.buttons {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--space-3) var(--space-4);
}

.buttons :deep(.ant-btn) {
  max-width: 100%;
  height: auto;
  white-space: normal;
}
</style>
