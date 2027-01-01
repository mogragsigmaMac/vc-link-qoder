<script setup lang="ts">
import { ApiOutlined, ArrowRightOutlined, CodeOutlined, DownloadOutlined, RobotOutlined, SafetyOutlined } from "@ant-design/icons-vue";
import { Alert, Button } from "ant-design-vue";
import { computed, nextTick, ref } from "vue";
import { RouterLink } from "vue-router";
import type { Role } from "../api/types";
import PageHeader from "../components/PageHeader.vue";
import WorkPage from "../components/WorkPage.vue";
import StatusTag from "../components/StatusTag.vue";
import BundleDownload from "../components/integrations/BundleDownload.vue";
import GuideText from "../components/integrations/GuideText.vue";
import McpSteps from "../components/integrations/McpSteps.vue";
import { bundles, skillSource } from "../lib/bundles";
import {
  clients, skills, tabs, createGuide, markdown, untrusted, result, cliCommands, cliError,
  cliReads, cliRemove, cliWrite, skillError, type Agent, type Platform,
} from "../lib/integrations/guide";
import { trustedEntry } from "../lib/trust";
import { session } from "../state/session";

const icons = { codex: CodeOutlined, qoder: RobotOutlined, dsh: ApiOutlined };
const previewLabel = window.location.protocol === "http:" ? "当前为 HTTP 预览模式" : "当前入口仅供预览";
const platforms: Platform[] = ["macOS", "Windows"];
const tab = ref(0);
const agent = ref<Agent>("codex");
const platform = ref<Platform>(navigator.userAgent.includes("Windows") ? "Windows" : "macOS");
const profile = ref<Role>(session.principal?.role ?? "admin");
const full = ref(false);
const guide = computed(() => createGuide(
  agent.value, platform.value, profile.value, trustedEntry.value ? window.location.origin : null,
));
const cli = computed(() => bundles.filter(file => file.kind === "cli" && file.platform === platform.value));
const selectedSkills = computed(() => {
  const names = profile.value === "admin" ? ["vc-link"] : ["vc-link", guide.value.skill.name];
  return names.map(name => ({
    name,
    file: bundles.find(file => file.kind === "skill" && file.name === name),
  }));
});

function download() {
  if (!trustedEntry.value) return;
  const content = markdown(guide.value, [
    ...cli.value,
    ...selectedSkills.value.flatMap(({ file }) => file ? [file] : []),
  ]);
  const anchor = document.createElement("a");
  anchor.href = URL.createObjectURL(new Blob([content], { type: "text/markdown;charset=utf-8" }));
  anchor.download = `vc-link-${agent.value}-${platform.value}-${guide.value.skill.name}-v1.md`;
  anchor.click();
  setTimeout(() => URL.revokeObjectURL(anchor.href), 1000);
}

async function switchTab(index: number) {
  tab.value = (index + tabs.length) % tabs.length;
  await nextTick();
  document.getElementById(`guide-tab-${tab.value}`)?.focus();
}
</script>

<template>
  <WorkPage>
    <div class="onboarding">
      <PageHeader
        title="Agent 接入中心"
        description="连接本地 Agent，直接在对话中查询项目和待办。"
      >
        <template #actions>
          <Button
            :disabled="!trustedEntry"
            @click="download"
          >
            <template #icon>
              <DownloadOutlined aria-hidden="true" />
            </template>
            下载当前指引
          </Button>
        </template>
      </PageHeader>
      <div
        role="tablist"
        class="tabs"
        aria-label="接入方式"
        @keydown.right.prevent="switchTab(tab + 1)"
        @keydown.left.prevent="switchTab(tab - 1)"
        @keydown.home.prevent="switchTab(0)"
        @keydown.end.prevent="switchTab(tabs.length - 1)"
      >
        <button
          v-for="(name, index) in tabs"
          :id="`guide-tab-${index}`"
          :key="name"
          role="tab"
          type="button"
          aria-controls="guide-panel"
          :tabindex="tab === index ? 0 : -1"
          :aria-selected="tab === index"
          @click="tab = index"
        >
          {{ name }}
        </button>
      </div>
      <div
        id="guide-panel"
        class="stack"
        role="tabpanel"
        :aria-labelledby="`guide-tab-${tab}`"
      >
        <Alert
          v-if="!trustedEntry"
          type="warning"
          show-icon
          :message="previewLabel + '。' + untrusted"
        />
        <section class="card">
          <div class="line">
            <h2>你在用哪个 Agent？</h2>
            <div
              v-if="tab === 0"
              class="segments"
              role="group"
              aria-label="指引显示方式"
            >
              <button
                type="button"
                :aria-pressed="!full"
                @click="full = false"
              >
                分步看
              </button>
              <button
                type="button"
                :aria-pressed="full"
                @click="full = true"
              >
                完整清单
              </button>
            </div>
          </div>
          <div
            class="agents"
            role="group"
            aria-label="选择本地 Agent"
          >
            <button
              v-for="(client, id) in clients"
              :key="id"
              type="button"
              :aria-pressed="agent === id"
              @click="agent = id"
            >
              <component
                :is="icons[id]"
                aria-hidden="true"
              />
              {{ client.name }}
            </button>
          </div>
          <div
            v-if="tab === 0"
            class="line intro"
          >
            <div class="row">
              <strong>直接连接 · MCP</strong>
              <StatusTag
                tone="success"
                label="推荐"
              />
              <span class="muted">无需安装 CLI 或 Skill</span>
            </div>
            <button
              class="plain-button"
              type="button"
              @click="switchTab(2)"
            >
              改用本地 CLI <ArrowRightOutlined aria-hidden="true" />
            </button>
          </div>
        </section>

        <McpSteps
          v-if="tab < 2"
          :key="agent + tab"
          v-model:full="full"
          class="card"
          :guide="guide"
          :manual="tab === 1"
          @skills="switchTab(3)"
        />

        <section
          v-else-if="tab === 2"
          class="stack card"
        >
          <div class="line">
            <h2>让 {{ guide.client.name }} 使用命令行</h2>
            <div
              class="segments"
              role="group"
              aria-label="选择操作系统"
            >
              <button
                v-for="os in platforms"
                :key="os"
                type="button"
                :aria-pressed="platform === os"
                @click="platform = os"
              >
                {{ os }}
              </button>
            </div>
          </div>
          <p>vcl 可独立查询任务和上传本地文件，无需配置 MCP。先运行 <code>vcl --help</code>，已安装可从第 2 步开始。</p>
          <h3>1 按设备架构选择 {{ platform }} 安装包</h3>
          <p
            v-if="cli.length"
            class="muted"
          >
            {{ platform === "macOS" ? "在“关于本机”查看芯片。Apple 芯片选 arm64，Intel 芯片选 x86_64。" : "在“设置 → 系统 → 系统信息”查看系统类型。x64 处理器选 x86_64。" }}
          </p>
          <BundleDownload
            v-for="file in cli"
            :key="file.filename"
            :file="file"
          />
          <div
            v-if="!cli.length"
            class="notice"
          >
            当前没有 {{ platform }} 独立安装包。下方仅适用于已安装 vcl 的设备。
            <button
              class="plain-button"
              type="button"
              @click="switchTab(0)"
            >
              改用 MCP 连接
            </button>
          </div>
          <p v-else>
            {{ guide.install }} 如果没有匹配的架构，请改用 MCP。不要绕过系统安全检查。
          </p>
          <h3>2 设置本机环境</h3>
          <GuideText
            v-if="guide.base"
            code
            :text="guide.base"
            label="复制地址设置命令"
          />
          <p v-if="guide.base">
            {{ guide.credential }}
          </p>
          <p v-else>
            VCL_BASE_URL 是 VC Link 的服务根地址，不是 MCP 端点。可信入口会提供适用于
            {{ platform }} 的地址设置命令。请勿把当前页面地址用作带凭据的连接地址。
          </p>
          <h3>3 先在终端查询，再交给 Agent 验证</h3>
          <GuideText
            code
            :text="cliCommands"
            label="复制只读命令"
          />
          <GuideText
            :text="guide.cliVerify"
            label="复制验证语"
          />
          <p>{{ result }}</p>
          <details>
            <summary>查看其他命令与上传示例</summary>
            <p>先列出可见项目，再将示例中的项目和任务编号换成自己的。</p>
            <pre class="mono">{{ cliReads }}</pre>
            <p>下列命令会把本地日志作为证据上传到 VCL 项目。确认权限、目标和内容后再执行，不用于接入验证。</p>
            <pre class="mono">{{ cliWrite }}</pre>
          </details>
          <details>
            <summary>排查、升级与卸载</summary>
            <p>{{ cliError }}</p>
            <p>{{ cliRemove }}</p>
          </details>
        </section>

        <section
          v-else
          class="stack card"
        >
          <div class="line">
            <h2>给 {{ guide.client.name }} 添加工作流程</h2>
            <select
              v-model="profile"
              aria-label="选择 Skill"
            >
              <option
                v-for="(item, id) in skills"
                :key="id"
                :value="id"
              >
                {{ item.title }} · {{ item.name }}
              </option>
            </select>
          </div>
          <p>先通过 MCP 或 CLI 接入。基础包用于确认身份、查询待办和追踪关联。岗位包依赖基础包，不改变账号权限。每个 ZIP 包含同名文件夹和 SKILL.md。</p>
          <h3>{{ trustedEntry ? "1 预览并下载，已安装的包可跳过" : "1 预览技能内容，可在上方切换岗位" }}</h3>
          <template
            v-for="{ name, file } in selectedSkills"
            :key="name"
          >
            <BundleDownload
              v-if="file"
              :file="file"
            >
              <details v-if="skillSource[name]">
                <summary>预览 {{ name }} 的 SKILL.md</summary>
                <pre class="mono">{{ skillSource[name] }}</pre>
              </details>
            </BundleDownload>
            <p
              v-else
              class="notice"
            >
              {{ name }} 暂未发布，可继续用 MCP 或 CLI 查询。
            </p>
          </template>
          <h3>2 导入 {{ guide.client.name }}</h3>
          <p>{{ guide.client.skills }}</p>
          <h3>3 确认已调用 {{ guide.skill.name }}</h3>
          <GuideText
            :text="guide.skillVerify"
            label="复制试用语"
          />
          <p>核对技能名称和实际工具调用记录。只有 Agent 根据真实结果作答才算验证通过，写回前需另行确认。</p>
          <details>
            <summary>未发现 Skill？如何更新和移除？</summary>
            <p>{{ skillError }}</p>
          </details>
        </section>

        <p
          v-if="trustedEntry"
          class="footnote muted"
        >
          <SafetyOutlined aria-hidden="true" />
          请在本机填写个人 Key，不要发给 Agent。
          <RouterLink to="/me/keys">
            我的 Key
          </RouterLink>
        </p>
      </div>
    </div>
  </WorkPage>
</template>

<style scoped>
.onboarding {
  max-width: 1040px;
  margin: 0 auto;
  overflow-wrap: anywhere;
}

h2, h3 {
  font-size: var(--font-lg);
  font-weight: 600;
}

h3 {
  font-size: var(--font);
  margin-top: var(--space-2);
}

.tabs, .agents, .row, .line, .segments {
  display: flex;
  align-items: center;
  gap: var(--space-3);
}

.tabs {
  gap: var(--space-6);
  margin-bottom: var(--space-5);
  border-bottom: 1px solid var(--color-border);
}

.tabs button, .segments button, .agents button {
  font: inherit;
  color: inherit;
  cursor: pointer;
  background: none;
  border: 0;
}

.tabs button {
  padding: var(--space-2) 0;
  border-bottom: 2px solid transparent;
}

.tabs button[aria-selected="true"] {
  color: var(--color-primary);
  border-bottom-color: currentColor;
  font-weight: 600;
}

.tabs button:hover, .segments button:hover {
  color: var(--color-primary);
}

.card {
  padding: var(--space-6);
  border: 1px solid var(--color-border);
  border-radius: var(--radius);
  background: var(--color-surface);
}

.stack {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  gap: var(--space-4);
}

.line, .row {
  flex-wrap: wrap;
}

.line {
  justify-content: space-between;
}

.intro {
  margin-top: var(--space-4);
  border-top: 1px solid var(--color-border);
  padding-top: var(--space-4);
}

.segments {
  gap: var(--space-1);
  padding: var(--space-1);
  background: var(--color-canvas);
  border-radius: var(--radius);
}

.segments button {
  font-size: var(--font-sm);
  padding: var(--space-1) var(--space-2);
  color: var(--color-text-secondary);
  border-radius: var(--space-1);
}

.segments button[aria-pressed="true"] {
  background: var(--color-surface);
  color: var(--color-primary);
  font-weight: 600;
}

.agents {
  align-items: stretch;
  margin-top: var(--space-4);
}

.agents button {
  display: flex;
  align-items: center;
  gap: var(--space-3);
  flex: 1;
  min-width: 0;
  padding: var(--space-4);
  font-weight: 600;
  border: 1px solid var(--color-border-strong);
  border-radius: var(--radius);
}

.agents button::after {
  content: "";
  width: var(--space-4);
  height: var(--space-4);
  border-radius: 50%;
  border: 1px solid var(--color-border-strong);
  margin-left: auto;
  flex: none;
}

.agents :deep(.anticon) {
  font-size: var(--font-xl);
}

.agents button:hover, .agents button[aria-pressed="true"] {
  border-color: var(--color-primary);
  color: var(--color-primary);
}

.agents button[aria-pressed="true"] {
  background: var(--color-primary-soft);
}

.agents button[aria-pressed="true"]::after {
  border: var(--space-1) solid var(--color-primary);
}

summary {
  cursor: pointer;
  color: var(--color-primary);
}

details p, pre {
  margin-top: var(--space-2);
}

pre {
  white-space: pre-wrap;
  overflow-wrap: anywhere;
  max-height: 24em;
  overflow: auto;
}

select {
  padding: var(--space-1) var(--space-2);
  background: var(--color-surface);
  border: 1px solid var(--color-border-strong);
  border-radius: var(--radius);
}

.footnote, .muted {
  font-size: var(--font-sm);
}

.notice {
  padding: var(--space-3);
  background: var(--color-warning-soft);
  color: var(--color-warning);
  border-radius: var(--radius);
}

@media (max-width: 720px) {
  .card { padding: var(--space-4); }
  .agents, .tabs, .line, .row { gap: var(--space-2); }
  .tabs { justify-content: space-between; }
  .agents button {
    flex-direction: column;
    gap: var(--space-2);
    padding: var(--space-3) var(--space-1);
    font-size: var(--font-sm);
    line-height: 1.4;
  }
  .agents button::after { display: none; }
}
</style>
