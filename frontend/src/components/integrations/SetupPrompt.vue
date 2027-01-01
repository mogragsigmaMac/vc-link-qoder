<script setup lang="ts">
import { RouterLink } from "vue-router";
import { pathPlaceholder } from "../../lib/integrations/guide";
import { recoveryEnabled } from "../../lib/trust";
import GuideText from "./GuideText.vue";

defineProps<{ client: string; text: string }>();
</script>

<template>
  <div class="setup">
    <p>
      将提示词粘贴到 {{ client }}，把第一行的 <strong>{{ pathPlaceholder }}</strong> 换成你的文件路径，再发送。
    </p>
    <p class="muted">
      <template v-if="recoveryEnabled">
        可在
        <RouterLink to="/me/keys">
          我的 Key
        </RouterLink>
        下载有副本的个人 .key 文件。
      </template>
      已有文件可直接使用。只填路径，不粘贴 Key，也不要添加文件附件。
      <template v-if="!recoveryEnabled">
        没有文件或受保护的服务地址？请联系管理员。
      </template>
    </p>
    <GuideText
      prompt
      :text="text"
      :label="'复制给 ' + client"
    >
      <slot />
    </GuideText>
  </div>
</template>

<style scoped>
.setup {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  gap: var(--space-3);
}

strong {
  color: var(--color-primary);
}

.muted {
  font-size: var(--font-sm);
}
</style>
