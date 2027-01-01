<script setup lang="ts">
import {
  ApartmentOutlined,
  ApiOutlined,
  BugOutlined,
  BuildOutlined,
  CheckSquareOutlined,
  ExperimentOutlined,
  FileTextOutlined,
  FlagOutlined,
  FolderOutlined,
  InboxOutlined,
  KeyOutlined,
  LayoutOutlined,
  LogoutOutlined,
  MenuOutlined,
  ProfileOutlined,
  ReadOutlined,
  TeamOutlined,
} from "@ant-design/icons-vue";
import { Alert, Button, Select } from "ant-design-vue";
import { computed, ref, watch, type Component } from "vue";
import { RouterLink, useRoute, useRouter } from "vue-router";
import { useAction } from "../composables/useAction";
import { ROLE } from "../lib/labels";
import { chooseProject, currentProject, projects } from "../state/project";
import { role, session, signOut } from "../state/session";
import GlobalSearch from "./GlobalSearch.vue";
import StatusTag from "./StatusTag.vue";
import { vLabel } from "../lib/vLabel";

interface NavItem {
  name: string;
  label: string;
  icon: Component;
  child?: boolean;
}

const PROJECT_NAV: NavItem[] = [
  { name: "requirements", label: "原始需求", icon: ReadOutlined },
  { name: "prds", label: "PRD", icon: FileTextOutlined },
  { name: "ui-specs", label: "UI 规范", icon: LayoutOutlined, child: true },
  { name: "designs", label: "系统设计", icon: ApartmentOutlined },
  { name: "tasks", label: "开发任务", icon: ProfileOutlined },
  { name: "test-cases", label: "测试用例", icon: CheckSquareOutlined },
  { name: "builds", label: "Build 基线", icon: BuildOutlined },
  { name: "test-runs", label: "测试运行", icon: ExperimentOutlined },
  { name: "feedback", label: "测试反馈", icon: BugOutlined },
  { name: "impact", label: "影响标记", icon: FlagOutlined },
];
const ADMIN_NAV: NavItem[] = [
  { name: "admin-projects", label: "项目", icon: FolderOutlined },
  { name: "admin-members", label: "成员与角色", icon: TeamOutlined },
  { name: "admin-keys", label: "Key 管理", icon: KeyOutlined },
];

const route = useRoute();
const router = useRouter();
const { busy, run } = useAction();
const navOpen = ref(false);
watch(
  () => route.fullPath,
  () => (navOpen.value = false),
);

const projectOptions = computed(() =>
  projects.value.map((project) => ({
    value: project.key,
    label: project.status === "archived" ? `${project.name}（已归档）` : project.name,
  })),
);

async function switchProject(key: unknown): Promise<void> {
  if (typeof key !== "string") return;
  if (typeof route.params.project === "string") {
    // The open item belongs to the old project, so only the page carries over.
    await router.push({ name: route.name ?? "inbox", params: { project: key } });
  } else chooseProject(key);
}

const leave = () =>
  run(async () => {
    await signOut();
    await router.replace({ name: "login" });
  });
</script>

<template>
  <div class="app-shell">
    <a
      class="skip"
      href="#main"
    >跳到正文</a>
    <div
      v-if="navOpen"
      class="scrim"
      @click="navOpen = false"
    />
    <nav
      id="main-nav"
      :class="{ open: navOpen }"
      aria-label="主导航"
    >
      <RouterLink
        class="brand"
        :to="{ name: 'inbox' }"
      >
        <img
          src="/favicon.svg"
          alt=""
          width="24"
          height="24"
        >
        VC Link
      </RouterLink>
      <ul>
        <li>
          <RouterLink
            class="item"
            :to="{ name: 'inbox' }"
          >
            <InboxOutlined aria-hidden="true" />收件箱
          </RouterLink>
        </li>
        <li>
          <RouterLink
            class="item"
            :to="{ name: 'integrations' }"
          >
            <ApiOutlined aria-hidden="true" />Agent 接入中心
          </RouterLink>
        </li>
        <li>
          <RouterLink
            class="item"
            :to="{ name: 'my-keys' }"
          >
            <KeyOutlined aria-hidden="true" />我的 Key
          </RouterLink>
        </li>
      </ul>
      <ul v-if="currentProject !== null">
        <li
          v-for="item in PROJECT_NAV"
          :key="item.name"
        >
          <RouterLink
            class="item"
            :class="{ child: item.child }"
            :to="{ name: item.name, params: { project: currentProject.key } }"
          >
            <component
              :is="item.icon"
              aria-hidden="true"
            />{{ item.label }}
          </RouterLink>
        </li>
      </ul>
      <template v-if="role === 'admin'">
        <p
          id="admin-nav"
          class="group muted"
        >
          管理后台
        </p>
        <ul aria-labelledby="admin-nav">
          <li
            v-for="item in ADMIN_NAV"
            :key="item.name"
          >
            <RouterLink
              class="item"
              :to="{ name: item.name }"
            >
              <component
                :is="item.icon"
                aria-hidden="true"
              />{{ item.label }}
            </RouterLink>
          </li>
        </ul>
      </template>
    </nav>
    <div class="page">
      <header class="topbar">
        <Button
          class="menu"
          type="text"
          aria-label="打开导航"
          aria-controls="main-nav"
          :aria-expanded="navOpen"
          @click="navOpen = true"
        >
          <template #icon>
            <MenuOutlined aria-hidden="true" />
          </template>
        </Button>
        <Select
          v-if="currentProject !== null"
          v-label="'切换项目'"
          class="project"
          :value="currentProject.key"
          :options="projectOptions"
          @change="switchProject"
        />
        <GlobalSearch
          v-if="currentProject !== null"
          :key="currentProject.key"
          :project="currentProject.key"
        />
        <div class="account">
          <span class="user">{{ session.principal?.user.name }}</span>
          <StatusTag :label="ROLE[role]" />
          <Button
            type="text"
            aria-label="退出登录"
            title="退出登录"
            :loading="busy"
            @click="leave"
          >
            <template #icon>
              <LogoutOutlined aria-hidden="true" />
            </template>
          </Button>
        </div>
      </header>
      <Alert
        v-if="currentProject?.status === 'archived' && route.params.project"
        banner
        type="info"
        message="这个项目已归档，只能查看。"
      />
      <main
        id="main"
        tabindex="-1"
      >
        <slot />
      </main>
    </div>
  </div>
</template>

<style scoped>
.app-shell {
  display: flex;
  height: 100%;
}

.skip {
  position: absolute;
  z-index: 20;
  top: var(--space-2);
  left: var(--space-2);
  padding: var(--space-1) var(--space-3);
  background: var(--color-surface);
  transform: translateY(-200%);
}

.skip:focus {
  transform: none;
}

nav {
  display: flex;
  flex: none;
  flex-direction: column;
  gap: var(--space-2);
  width: var(--nav-width);
  padding: 0 var(--space-2) var(--space-4);
  overflow-y: auto;
  border-right: 1px solid var(--color-border);
  background: var(--color-surface);
}

.brand {
  display: flex;
  flex: none;
  align-items: center;
  gap: var(--space-2);
  height: var(--topbar-height);
  padding: 0 var(--space-3);
  color: var(--color-text);
  font-size: var(--font-lg);
  font-weight: 600;
}

.item {
  display: flex;
  align-items: center;
  gap: var(--space-3);
  height: 34px;
  margin-bottom: 2px;
  padding: 0 var(--space-3);
  border-radius: var(--radius);
  color: var(--color-text);
  transition: background-color 150ms ease-out;
}

.item :deep(.anticon) {
  color: var(--color-text-secondary);
  font-size: var(--font-lg);
}

.item:hover {
  background: var(--color-canvas);
}

.item:focus-visible {
  outline-offset: -2px;
}

.item.router-link-active {
  background: var(--color-primary-soft);
  color: var(--color-primary-hover);
  font-weight: 600;
}

.item.router-link-active :deep(.anticon) {
  color: var(--color-primary);
}

.child {
  margin-left: var(--space-5);
}

.group {
  padding: var(--space-2) var(--space-3) 0;
  font-size: var(--font-xs);
}

.page {
  display: flex;
  flex: 1;
  flex-direction: column;
  min-width: 0;
}

.topbar {
  display: flex;
  flex: none;
  align-items: center;
  gap: var(--space-3);
  height: var(--topbar-height);
  padding: 0 var(--space-6);
  border-bottom: 1px solid var(--color-border);
  background: var(--color-surface);
}

.menu {
  display: none;
}

.project {
  width: 180px;
}

.account {
  display: flex;
  flex: none;
  align-items: center;
  gap: var(--space-2);
  margin-left: auto;
}

main {
  flex: 1;
  min-height: 0;
  overflow: hidden;
}

main:focus {
  outline: none;
}

@media (max-width: 900px) {
  nav {
    position: fixed;
    z-index: 15;
    inset: 0 auto 0 0;
    visibility: hidden;
    transform: translateX(-100%);
    transition:
      transform 200ms cubic-bezier(0.16, 1, 0.3, 1),
      visibility 200ms;
  }

  nav.open {
    visibility: visible;
    transform: none;
  }

  .scrim {
    position: fixed;
    z-index: 14;
    inset: 0;
    background: rgb(31 35 40 / 32%);
  }

  .menu {
    display: inline-flex;
    flex: none;
    align-items: center;
    justify-content: center;
  }

  .topbar {
    padding: 0 var(--space-3);
  }
}

@media (max-width: 640px) {
  .topbar {
    flex-wrap: wrap;
    height: auto;
    padding-block: var(--space-2);
  }

  .project {
    flex: 1;
    width: auto;
    min-width: 0;
  }

  .user {
    display: none;
  }

  .global-search {
    order: 1;
    width: 100%;
  }
}
</style>
