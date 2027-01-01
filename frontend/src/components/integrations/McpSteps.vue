<script setup lang="ts">
import { ArrowRightOutlined, DownOutlined } from "@ant-design/icons-vue";
import { computed, nextTick, ref } from "vue";
import { RouterLink } from "vue-router";
import { mcpError, mcpPermissions, mcpRemove, result, safety, type Guide } from "../../lib/integrations/guide";
import GuideText from "./GuideText.vue";

const props = defineProps<{ guide: Guide; manual: boolean }>();
defineEmits<{ skills: [] }>();
const full = defineModel<boolean>("full", { required: true });
const steps = computed(() => [
  { id: "setup", title: props.guide.setup ? `让 ${props.guide.client.name} 帮我配置` : `在 ${props.guide.client.name} 中找到 MCP 设置` },
  { id: "auth", title: props.guide.url ? "在本机授权或手动配置" : "了解连接参数与授权方式" },
  { id: "verify", title: `回到 ${props.guide.client.name}，验证身份和待办` },
] as const);
type Step = (typeof steps.value)[number]["id"];
const selected = ref<Step>("setup");
const expanded = (id: Step) => props.manual || full.value || selected.value === id;

async function show(id: Step) {
  selected.value = id;
  await nextTick();
  document.getElementById("mcp-" + id)?.focus();
}
</script>

<template>
  <div>
    <div
      v-if="manual"
      class="about"
    >
      <h2>直接调用 VC Link 工具</h2>
      <p>MCP 连接现有服务，无需安装服务端。可以查询待办、任务上下文和版本差异。{{ mcpPermissions }}</p>
    </div>
    <section
      v-for="({ id, title }, index) in steps.slice(manual ? 1 : 0)"
      :key="id"
      class="step"
    >
      <span
        class="marker"
        :class="{ active: expanded(id) }"
        aria-hidden="true"
      >{{ index + 1 }}</span>
      <div class="body">
        <h3 v-if="manual">
          {{ title }}
        </h3>
        <h3 v-else>
          <button
            :id="'mcp-' + id"
            type="button"
            :aria-expanded="expanded(id)"
            :aria-controls="'content-' + id"
            @click="full = false; selected = id"
          >
            {{ title }}
            <DownOutlined aria-hidden="true" />
          </button>
        </h3>
        <div
          v-show="expanded(id)"
          :id="'content-' + id"
          class="content"
        >
          <template v-if="id === 'setup' && !guide.setup">
            <p>打开 <strong>{{ guide.client.entry }}</strong>。使用 MCP 可直接查询项目和待办，不需要安装 VC Link 服务端。</p>
            <div v-if="!full">
              <button
                type="button"
                class="plain-button"
                @click="show('auth')"
              >
                查看连接参数 <ArrowRightOutlined aria-hidden="true" />
              </button>
            </div>
          </template>
          <template v-else-if="id === 'setup'">
            <div class="line">
              <span>发送下方说明，确认改动后再授权。</span>
              <a
                :href="guide.client.site"
                target="_blank"
                rel="noopener noreferrer"
              >还没安装？打开 {{ guide.client.name }} 官方指引 ↗</a>
            </div>
            <p class="muted">
              {{ mcpPermissions }}
            </p>
            <GuideText
              v-if="guide.setup"
              :text="guide.setup"
              :label="'复制给 ' + guide.client.name"
              @copied="!full && show('auth')"
            >
              <button
                type="button"
                class="plain-button"
                @click="show('verify')"
              >
                我已配置，直接验证 <ArrowRightOutlined aria-hidden="true" />
              </button>
            </GuideText>
          </template>
          <template v-else-if="id === 'auth'">
            <p v-if="manual || guide.url">
              打开 <strong>{{ guide.client.entry }}</strong>。已有同名连接时先核对地址，避免重复添加或覆盖。
            </p>
            <p>服务名 <code>vc-link</code>，传输方式 Streamable HTTP，认证方式 Bearer。</p>
            <GuideText
              v-if="guide.url"
              code
              :text="guide.url"
              label="复制 MCP 地址"
            />
            <p>{{ guide.url ? guide.client.authorization : guide.client.authPreview }}</p>
            <details
              v-if="guide.snippet"
              :key="guide.agent"
              :open="manual"
            >
              <summary>{{ guide.client.snippetLabel }}</summary>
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
            <p
              v-if="guide.url"
              class="note"
            >
              {{ safety }}
              <RouterLink to="/me/keys">
                我的 Key
              </RouterLink>
            </p>
            <div v-if="!full && !manual">
              <button
                type="button"
                class="plain-button"
                @click="show('verify')"
              >
                {{ guide.url ? "下一步，验证接入" : "查看验证示例" }} <ArrowRightOutlined aria-hidden="true" />
              </button>
            </div>
          </template>
          <template v-else>
            <GuideText
              :text="guide.verify"
              label="复制验证语"
            >
              <button
                type="button"
                class="plain-button"
                @click="$emit('skills')"
              >
                {{ guide.url ? "按需安装 Skill" : "预览 Skill" }} <ArrowRightOutlined aria-hidden="true" />
              </button>
            </GuideText>
            <p><strong>预期结果</strong> {{ result }}</p>
            <details>
              <summary>排查或移除连接</summary>
              <p>{{ mcpError }}</p>
              <p>{{ mcpRemove }}</p>
            </details>
          </template>
        </div>
      </div>
    </section>
  </div>
</template>

<style scoped>
.about {
  margin-bottom: var(--space-5);
}

h2, h3, .marker {
  font-size: var(--font-lg);
  font-weight: 600;
}

.step {
  display: flex;
  position: relative;
  gap: var(--space-3);
}

.step:not(:last-child) {
  padding-bottom: var(--space-5);
}

.step:not(:last-child)::before {
  content: "";
  position: absolute;
  left: var(--space-3);
  top: var(--space-8);
  bottom: var(--space-1);
  border-left: 1px solid var(--color-border);
}

.marker {
  display: grid;
  place-items: center;
  flex: none;
  width: var(--space-6);
  height: var(--space-6);
  border-radius: 50%;
  color: var(--color-text-secondary);
  background: var(--color-canvas);
  border: 1px solid var(--color-border);
  font-size: var(--font-sm);
}

.active {
  color: var(--color-surface);
  border-color: var(--color-primary);
  background: var(--color-primary);
}

.body {
  flex: 1;
  min-width: 0;
}

h3 button, .line {
  display: flex;
  align-items: center;
  gap: var(--space-2);
  justify-content: space-between;
}

h3 button {
  width: 100%;
  padding: 0;
  color: var(--color-text);
  background: transparent;
  border: 0;
  text-align: left;
  font: inherit;
}

h3 button, summary {
  cursor: pointer;
}

h3 button:hover, summary {
  color: var(--color-primary);
}

h3 :deep(.anticon) {
  color: var(--color-text-secondary);
  font-size: var(--font-sm);
}

h3 button[aria-expanded=true] :deep(.anticon) {
  transform: rotate(180deg);
}

.content {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  gap: var(--space-3);
  margin-top: var(--space-3);
}

.line {
  flex-wrap: wrap;
}

a, summary, .note {
  font-size: var(--font-sm);
}

details > * + *, .about p {
  margin-top: var(--space-2);
}

.note {
  padding: var(--space-3);
  border-radius: var(--radius);
  color: var(--color-warning);
  background: var(--color-warning-soft);
}

@media (max-width: 640px) {
  .step { gap: var(--space-2); }
  h3 { font-size: var(--font); }
}
</style>
