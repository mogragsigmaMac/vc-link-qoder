import { createRouter, createWebHistory, type RouteRecordRaw } from "vue-router";
import type { Role } from "./api/types";
import { ARTIFACT_KINDS, KIND_PAGE } from "./lib/routes";
import { chooseProject, currentProject, projects } from "./state/project";
import { restoreSession, session } from "./state/session";

declare module "vue-router" {
  interface RouteMeta {
    signedIn?: boolean;
    role?: Role;
    title: string;
  }
}

const artifactRoutes: RouteRecordRaw[] = ARTIFACT_KINDS.map((kind) => ({
  path: `/p/:project/${KIND_PAGE[kind].name}`,
  name: KIND_PAGE[kind].name,
  component: () => import("./views/artifacts/ArtifactView.vue"),
  props: (route) => ({ project: String(route.params.project), kind }),
  meta: { signedIn: true, title: KIND_PAGE[kind].title },
}));

const projectPage = (
  name: string,
  title: string,
  component: RouteRecordRaw["component"],
): RouteRecordRaw =>
  ({
    path: `/p/:project/${name}`,
    name,
    component,
    props: true,
    meta: { signedIn: true, title },
  }) as RouteRecordRaw;

const adminPage = (
  name: string,
  title: string,
  component: RouteRecordRaw["component"],
): RouteRecordRaw =>
  ({
    path: `/admin/${name}`,
    name: `admin-${name}`,
    component,
    meta: { signedIn: true, role: "admin", title },
  }) as RouteRecordRaw;

export const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: "/", redirect: { name: "inbox" } },
    {
      path: "/login",
      name: "login",
      component: () => import("./views/LoginView.vue"),
      meta: { title: "登录" },
    },
    {
      path: "/inbox",
      name: "inbox",
      component: () => import("./views/InboxView.vue"),
      meta: { signedIn: true, title: "收件箱" },
    },
    {
      path: "/integrations",
      name: "integrations",
      component: () => import("./views/IntegrationsView.vue"),
      meta: { signedIn: true, title: "Agent 接入中心" },
    },
    {
      path: "/me/keys",
      name: "my-keys",
      component: () => import("./views/MyKeysView.vue"),
      meta: { signedIn: true, title: "我的 Key" },
    },
    ...artifactRoutes,
    projectPage("builds", "Build 基线", () => import("./views/qa/BuildView.vue")),
    projectPage("test-runs", "测试运行", () => import("./views/qa/TestRunView.vue")),
    projectPage("feedback", "测试反馈", () => import("./views/qa/FeedbackView.vue")),
    projectPage("impact", "影响标记", () => import("./views/qa/ImpactView.vue")),
    adminPage("projects", "项目", () => import("./views/admin/ProjectView.vue")),
    adminPage("members", "成员与角色", () => import("./views/admin/MemberView.vue")),
    adminPage("keys", "Key 管理", () => import("./views/admin/KeyView.vue")),
    { path: "/:path(.*)*", redirect: { name: "inbox" } },
  ],
});

router.beforeEach(async (to) => {
  const signedIn = await restoreSession();
  if (to.name === "login") return signedIn ? { name: "inbox" } : true;
  if (!signedIn) return { name: "login", query: { next: to.fullPath } };
  if (to.meta.role !== undefined && session.principal?.role !== to.meta.role) {
    return { name: "inbox" };
  }
  const { project } = to.params;
  if (typeof project !== "string") return true;
  if (projects.value.some((item) => item.key === project)) {
    chooseProject(project);
    return true;
  }
  // The person lost access, or the address was mistyped.
  const fallback = currentProject.value;
  return fallback === null || to.name == null
    ? { name: "inbox" }
    : { name: to.name, params: { project: fallback.key } };
});

router.afterEach((to) => {
  document.title = `${to.meta.title} · VC Link`;
});
