<script setup lang="ts">
import { CheckOutlined, CopyOutlined } from "@ant-design/icons-vue";
import { Alert, Button, Modal } from "ant-design-vue";
import { ref } from "vue";
import type { IssuedKey } from "../../api/types";
import { copyText } from "../../lib/clipboard";
import { toast } from "../../lib/toast";
import { recoveryEnabled } from "../../lib/trust";

const props = defineProps<{ issued: IssuedKey }>();
const emit = defineEmits<{ close: [] }>();
const copied = ref(false);

async function copy(): Promise<void> {
  copied.value = await copyText(props.issued.api_key);
  if (!copied.value) toast.error("浏览器不允许自动复制，请手动选中后复制。");
}
</script>

<template>
  <Modal
    open
    :title="`${issued.user} 的新 Key`"
    :mask-closable="false"
    :keyboard="false"
    :closable="false"
  >
    <div class="issued">
      <Alert
        type="warning"
        show-icon
        :message="issued.recoverable || issued.personal_file ? '请妥善保管这把 Key' : '这把 Key 只显示这一次'"
        :description="issued.personal_file
          ? '请通过安全渠道交给本人。成员登录后可在“我的 Key”下载自己的文件。'
          : issued.recoverable && recoveryEnabled
            ? '成员可在“我的 Key”中复制，管理员可在本页按需查看。请通过安全渠道交给本人。'
            : '当前入口不支持再次取回。请妥善保存，并通过安全渠道交给本人。'"
      />
      <div class="key">
        <code
          class="mono"
          aria-label="新 Key"
        >{{ issued.api_key }}</code>
        <Button
          type="primary"
          @click="copy"
        >
          <template #icon>
            <CheckOutlined
              v-if="copied"
              aria-hidden="true"
            />
            <CopyOutlined
              v-else
              aria-hidden="true"
            />
          </template>
          {{ copied ? "已复制" : "复制" }}
        </Button>
      </div>
    </div>
    <template #footer>
      <Button @click="emit('close')">
        我已保存，关闭
      </Button>
    </template>
  </Modal>
</template>

<style scoped>
.issued {
  display: grid;
  gap: var(--space-4);
}

.key {
  display: flex;
  align-items: flex-start;
  gap: var(--space-3);
}

code {
  flex: 1;
  min-width: 0;
  padding: var(--space-1) var(--space-3);
  border: 1px solid var(--color-border);
  border-radius: var(--radius);
  background: var(--color-canvas);
  line-height: 22px;
  overflow-wrap: anywhere;
  user-select: all;
}
</style>
