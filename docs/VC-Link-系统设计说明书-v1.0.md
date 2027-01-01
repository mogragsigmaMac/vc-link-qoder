# VC Link 系统设计说明书（SDD）

## 文档控制信息

| 属性 | 内容 |
| --- | --- |
| 文档名称 | VC Link 系统设计说明书（Software Design Description） |
| 文档版本 | v1.0 |
| 文档状态 | 正式基线（MVP 已合入 `main` 分支） |
| 发布日期 | 2026-12-31 |
| 代码仓库 | `https://github.com/mogragsigmaMac/vc-link` |
| 代码基线 | `main` @ `79eeb15`（含 PR #1–#5，最新提交 `fix(auth,web): persist auth.login_failed and correct RouteForm code_impl copy (#5)`） |
| 配套文档 | 《VC Link 需求规格说明书（SRS）v1.0》（`/workspace/vc-link-srs/VC-Link-需求规格说明书-v1.0.md`） |
| 适用范围 | VC Link 单核三端后端服务（FastAPI `/api/v1`、FastMCP `/mcp`、`vcl` HTTP CLI、本地 `vcl-admin`）、PostgreSQL 持久化层、Vue 3 Web 工作台及阿里云原生直启部署体系 |
| 目标读者 | 系统架构师、后端与前端研发工程师（Dev）、测试工程师（QA）、系统管理员（Admin）、运维工程师及接入 VC Link 的个人 AI Agent 开发者 |

### 修订记录

| 版本 | 日期 | 基线提交 | 变更摘要 |
| --- | --- | --- | --- |
| v1.0 | 2026-12-31 | `79eeb15` | 基于 Phase 0–3 完整 MVP 基线（PR #1–#5）定稿，与《VC Link 需求规格说明书（SRS）v1.0》一一对齐。 |

---

## 第 1 章 总体技术架构与模块边界

### 1.1 技术栈与实装版本

所有依赖版本均核实自 `backend/pyproject.toml` 与 `frontend/package.json`：

| 层次 | 组件/库 | 实装版本约束 | 选型与职责说明 |
| --- | --- | --- | --- |
| 后端运行时 | Python | `>=3.12` | 使用 `uv` 管理虚拟环境与 `backend/uv.lock`，构建后端为 `hatchling` |
| Web / API 框架 | `fastapi` + `uvicorn[standard]` | `fastapi>=0.115.0`，`uvicorn>=0.32.0` | 提供 `/health` 与 `/api/v1/*` REST 接口（FastAPI 应用版本 `0.4.0`），并挂载 `/mcp` |
| MCP Server | `fastmcp` | `>=2.12.0` | 基于 Streamable HTTP 在同进程挂载 `/mcp`，复用同一服务层与鉴权逻辑 |
| ORM 与迁移 | `sqlmodel` + `sqlalchemy` + `alembic` + `psycopg[binary]` | `sqlmodel>=0.0.22`，`sqlalchemy>=2.0.36`，`alembic>=1.14.0`，`psycopg>=3.2.0` | 仅连接原生 PostgreSQL 16+，使用 `JSONB`、部分唯一索引与 PostgreSQL `ON CONFLICT` |
| 配置与校验 | `pydantic-settings` + `python-multipart` | `pydantic-settings>=2.6.0`，`python-multipart>=0.0.18` | 环境变量加载（`DATABASE_URL`、`VCL_*`）与二进制 `multipart/form-data` 上传 |
| CLI 与 HTTP 客户端 | `typer` + `httpx` | `typer>=0.15.0`，`httpx>=0.28.0` | 提供 `vcl`（纯 HTTP 客户端）与 `vcl-admin`（本地直连数据库）两个命令行入口 |
| 后端质量工具 | `ruff`、`mypy`、`pytest`、`pytest-asyncio` | `ruff>=0.8.0`，`mypy>=1.13.0`（`strict = true`），`pytest>=8.3.0` | 强制代码风格、严格静态类型与基于真实 PostgreSQL 的集成测试 |
| 前端框架 | `vue` + `vue-router` + `typescript` | `vue@^3.5.13`，`vue-router@^4.6.5`，`typescript@~5.9.3` | Vue 3 `<script setup>` + 原生响应式状态模块（无 Pinia），严格类型检查（`vue-tsc@^2.2.0`） |
| 前端 UI 与渲染 | `ant-design-vue` + `@ant-design/icons-vue` + `markdown-it` + `dayjs` | `ant-design-vue@^4.2.6`，`markdown-it@^15.3.0`，`dayjs@^1.11.23` | 统一通过 `src/theme/tokens.ts` 注入主题令牌与 CSS 变量 |
| 前端 API 契约 | `openapi-fetch` + `openapi-typescript` | `openapi-fetch@^0.17.0`，`openapi-typescript@^7.6.1` | 由后端 OpenAPI 自动生成 `frontend/src/api/schema.d.ts`，`make verify` 校验零漂移 |
| 前端构建与测试 | `vite`、`vitest`、`@vue/test-utils`、`eslint`、`@playwright/test` | `vite@^6.0.6`，`vitest@^2.1.8`，`eslint@^9.17.0`，`@playwright/test@^1.66.1` | Node.js 22 构建静态产物 `frontend/dist`，单元测试与真实浏览器 E2E 门禁 |
| 原生基础设施 | PostgreSQL + Nginx + systemd | Ubuntu 24.04 原生包（PostgreSQL 16+） | 严禁 Docker，使用原生服务与本地磁盘 `VCL_DATA_DIR` |

### 1.2 单核三端架构与核心硬约束

VC Link 采用**单核三端（Single Core, Three Entries）**架构，核心设计约束如下：

1. **无内置 LLM（Zero Built-in LLM）**：系统不内置大模型推理、不存外部模型密钥，仅作为团队共享的结构化事实源（Source of Truth）与工作流状态机；各角色的个人 AI Agent 通过 `/mcp` 或 `vcl` CLI 接入。
2. **一核三端 + 本地管理入口**：
   - **FastAPI `/api/v1`**：承载 Web 前端与 `vcl` CLI 的全部 HTTP 请求，以及 `/health` 健康探针。
   - **FastMCP `/mcp`**：在 `backend/vcl/adapters/api/app.py` 中以 `mcp_app = mcp.http_app(path="/mcp")` 创建 ASGI 子应用，挂接 `McpAuthMiddleware`，共享 `lifespan=mcp_app.lifespan` 并通过 `app.mount("/", mcp_app)` 挂载至同一进程。
   - **`vcl` HTTP CLI**：纯 HTTP 客户端（`backend/vcl/adapters/cli/`），通过 `httpx` 调用 `/api/v1`，**严禁直连或导入数据库模块**，凭据来源于 `VCL_API_KEY` 或权限为 `0600` 的 `~/.config/vcl/credentials`。
   - **`vcl-admin` 本地管理 CLI**：唯一允许直连 PostgreSQL 的本地运维工具（`backend/vcl/adapters/admin/main.py`），仅提供 `bootstrap`（空库创建首个超管）与 `reset-key`（超管密钥应急恢复）两个命令。
3. **无 Docker 约束**：仓库不包含任何 `Dockerfile` 或 Compose 配置；生产与本地联调均直接运行原生 PostgreSQL、Python `uv` 虚拟环境、`uvicorn`、systemd 与 Nginx。
4. **`uvicorn --workers 1` 强制单进程**：`deploy/vc-link-api.service` 与 `deploy/start.sh` 均强制指定 `--workers 1`。原因在于 FastMCP Streamable HTTP 在进程内存中维护 MCP 会话状态（session state），多 worker 会导致同一客户端的后续 MCP 请求被分发到无该会话状态的进程而失败。

### 1.3 后端分层边界与仓库目录树

后端严格遵循四层架构，并由 `backend/tests/test_architecture.py` 在每次 `make verify` 中以自动化测试强制守卫：

- `backend/vcl/domain/`：纯领域模型、枚举、错误码、RBAC 权限矩阵、`ref` 匹配决策、TraceLink 方向规则、Feedback/Impact/TestRun 校验模型。**严禁导入 `fastapi`、`fastmcp`、`typer`、`starlette`**。
- `backend/vcl/services/`：事务内业务用例编排、行级锁、编号分配、修订版本、影响传播、状态机与审计写入。**严禁导入 `fastapi`、`fastmcp`、`typer`、`starlette`**。
- `backend/vcl/db/`：SQLModel ORM 表定义（`models.py`）、数据库连接池与 `session_scope()`（`session.py`）、环境变量配置（`settings.py`）。
- `backend/vcl/adapters/`：四类薄适配层（`api/`、`mcp/`、`cli/`、`admin/`），仅负责协议解析、鉴权桥接与错误映射。测试同时强制 `adapters/cli/` **不得导入 `vcl.db`、`sqlmodel` 或 `sqlalchemy`**。

完整仓库目录结构（`main@79eeb15`）：

```text
vc-link/
├── .github/workflows/ci.yml        # GitHub Actions: 原生 PG + Nginx 执行 make verify 与 make e2e
├── AGENTS.md                       # 工程硬约束与验证契约
├── Makefile                        # verify / e2e / db-up / schema-check 等统一门禁目标
├── README.md                       # 本地启动与 QA 闭环示例
├── backend/
│   ├── alembic.ini                 # Alembic 迁移配置
│   ├── alembic/versions/           # 3 个增量迁移脚本（0001 ~ 0003）
│   ├── pyproject.toml              # Python 3.12+ 依赖、vcl/vcl-admin 入口、ruff/mypy/pytest 配置
│   ├── uv.lock                     # 锁定依赖树
│   ├── vcl/
│   │   ├── db/                     # models.py (24 表), session.py, settings.py
│   │   ├── domain/                 # artifacts, clock, enums, errors, feedback, ids, impact,
│   │   │                           # keys, parsing, principal, rbac, refs, test_runs, trace_rules
│   │   ├── services/               # access, admin, artifacts, audit, auth, builds, codes, evidence,
│   │   │                           # feedback, health, images, impact, inbox, keys, lineage, links,
│   │   │                           # locking, projects, refs, revisions, runs, trace, web_auth
│   │   └── adapters/
│   │       ├── api/                # app.py, browse.py, qa.py, deps.py, errors.py, responses.py, schemas.py
│   │       ├── mcp/                # auth.py, runtime.py, server.py, qa_tools.py
│   │       ├── cli/                # client.py, common.py, main.py, qa.py
│   │       └── admin/              # main.py (bootstrap, reset-key)
│   └── tests/                      # 27 个 pytest 模块（含架构守卫、RBAC、并发、MCP/CLI/API 集成测试）
├── frontend/
│   ├── package.json                # Vue 3 + Ant Design Vue 4 + openapi-fetch + Vitest + Playwright
│   ├── playwright.config.ts        # E2E 浏览器配置
│   ├── e2e/                        # 4 条核心业务 Playwright 冒烟用例 + fixtures.ts
│   ├── tests/                      # components.test.ts, lib.test.ts, session.test.ts
│   └── src/
│       ├── api/                    # schema.d.ts (自动生成), client.ts, types.ts, session.ts, artifacts.ts, qa.ts, admin.ts
│       ├── components/             # 26 个共享底座组件（AppShell, DataTable, DetailDrawer, GateNotice 等）
│       ├── composables/            # useAction.ts, useDrawer.ts, useLoader.ts
│       ├── lib/                    # clipboard, diff, errors, evidence, format, gate, impact, labels,
│       │                           # markdown, permissions, routes, toast, trace, vLabel
│       ├── state/                  # session.ts, project.ts（Vue 3 原生响应式全局状态）
│       ├── styles/base.css         # 全局基础样式
│       ├── theme/tokens.ts         # 唯一视觉令牌定义（Ant Design Vue ThemeConfig + CSS Variables）
│       ├── router.ts               # 15 条命名页面路由与全局登录/角色/项目守卫
│       └── views/                  # LoginView, InboxView, artifacts/, qa/, admin/
├── deploy/                         # 原生部署模板与启停脚本（systemd, Nginx, env, PG 初始化）
└── scripts/
    ├── export_openapi.py           # 导出 FastAPI OpenAPI 文档至 frontend/openapi.json
    └── e2e.sh                      # 独立临时库 + 临时端口的真实栈 Playwright E2E 驱动脚本
```

### 1.4 总体技术架构图

```mermaid
flowchart TB
  subgraph Clients["客户端与接入方"]
    Browser["Web 浏览器 (Vue 3 SPA)"]
    Agent["个人 AI Agent (MCP Client)"]
    Terminal["研发/测试终端 (vcl CLI)"]
    Ops["运维本地终端 (vcl-admin)"]
  end

  subgraph Edge["Nginx 反向代理与静态托管 (原生)"]
    NginxStatic["静态资源: /opt/vc-link/frontend/dist<br/>/assets/ immutable, / -> index.html"]
    NginxApi["反向代理: /api/ & /health<br/>Host=$http_host, client_max_body_size 500m"]
    NginxMcp["流式代理: /mcp<br/>proxy_buffering off, timeout 3600s"]
  end

  subgraph App["VC Link 单进程后端 (uvicorn --workers 1, 127.0.0.1:8000)"]
    subgraph Adapters["Adapters 适配层"]
      RestApi["FastAPI Router<br/>app.py + browse.py + qa.py (57 端点)"]
      McpSrv["FastMCP /mcp<br/>McpAuthMiddleware + 34 工具"]
    end
    subgraph Core["纯业务核心 (严禁导入 FastAPI/FastMCP/Typer)"]
      Services["Services 用例层 (23 模块)<br/>鉴权 / RBAC / 锁 / 状态机 / 溯源 / 审计"]
      Domain["Domain 领域层 (14 模块)<br/>枚举 / 错误码 / ref 规则 / 权限矩阵"]
    end
    DbLayer["DB 持久化层 (SQLModel + SQLAlchemy 2.0)"]
  end

  subgraph Storage["原生持久化存储"]
    PG[("PostgreSQL 16+<br/>24 张表 + JSONB + 约束索引")]
    FS[("本地磁盘 VCL_DATA_DIR<br/>ui-spec-images/ & evidence/")]
  end

  Browser -->|"Cookie + Origin"| NginxStatic
  Browser -->|"same-origin /api/v1"| NginxApi
  Agent -->|"Bearer vcl_..."| NginxMcp
  Terminal -->|"Bearer vcl_... + X-VCL-Channel: cli"| NginxApi

  NginxApi --> RestApi
  NginxMcp --> McpSrv
  RestApi --> Services
  McpSrv --> Services
  Services --> Domain
  Services --> DbLayer
  Ops -->|"直连 DATABASE_URL"| Services

  DbLayer --> PG
  Services --> FS
```

---

## 第 2 章 数据库 Schema 与持久化设计

### 2.1 Alembic 迁移链

迁移脚本位于 `backend/alembic/versions/`，按 Phase 顺序线性演进，全部支持 `upgrade()` 与 `downgrade()`：

| 迁移版本（`revision`） | 文件名 | `down_revision` | 新增数据表与结构变更 |
| --- | --- | --- | --- |
| `0001_phase0_identity` | `0001_phase0_identity.py` | `None` | 创建 6 张身份与审计表：`projects`、`users`、`project_members`、`api_keys`、`web_sessions`、`audit_events` |
| `0002_phase1_traceability` | `0002_phase1_traceability.py` | `0001_phase0_identity` | 创建 11 张溯源主链、构建与版本表：`code_counters`、`raw_requirements`、`prd_items`、`ui_specs`、`ui_spec_images`、`system_designs`、`dev_tasks`、`test_cases`、`builds`（含单基线部分唯一索引）、`revisions`、`trace_links` |
| `0003_phase2_qa_loop` | `0003_phase2_qa_loop.py` | `0002_phase1_traceability` | 创建 7 张 QA 闭环表：`test_runs`、`test_run_results`、`test_feedbacks`、`test_feedback_targets`、`evidences`、`impact_flags`、`impact_flag_tasks`；补充 `dev_tasks.source_feedback_id` 唯一索引与外键、`test_cases.last_run_id` 外键，并扩展 `trace_links` 的 `from_kind`/`to_kind` 及 `ck_trace_links_rel_ends`（`postgresql_not_valid=True`） |

### 2.2 全量数据表清单（24 张）

所有表定义核实自 `backend/vcl/db/models.py`，主键除联合主键与 `web_sessions.id_hash` 外均为 `UUID`。所有时间字段均使用 `DateTime(timezone=True)`（UTC）。

#### 2.2.1 身份、权限与审计表（6 张）

| 表名 | 核心字段 | 外键 | CHECK / UNIQUE 约束与索引 |
| --- | --- | --- | --- |
| `projects` | `id`, `key`(32), `name`(200), `status`(16), `created_at` | — | `ix_projects_key`（UNIQUE）；`ck_projects_status`：`status IN ('active','archived')` |
| `users` | `id`, `name`(200), `role`(16), `status`(16), `created_at` | — | `ix_users_name`（UNIQUE）；`ck_users_role`：`role IN ('admin','pm','dev','qa')`；`ck_users_status`：`status IN ('active','disabled')` |
| `project_members` | `project_id`, `user_id`（联合主键） | `projects.id`, `users.id` | `uq_project_members_pair(project_id, user_id)` |
| `api_keys` | `id`, `user_id`, `label`(100), `prefix`(8), `secret_hash`(64), `expires_at`, `last_used_at`, `last_channel`(8), `revoked_at`, `created_by`, `created_at` | `users.id`（`user_id`, `created_by`） | `ix_api_keys_prefix`（UNIQUE）；`ix_api_keys_user_id`；`ck_api_keys_last_channel`：`NULL` 或 `IN ('web','mcp','cli')` |
| `web_sessions` | `id_hash`(64, PK), `user_id`, `api_key_id`, `expires_at`, `revoked_at` | `users.id`, `api_keys.id` | `ix_web_sessions_user_id`、`ix_web_sessions_api_key_id` |
| `audit_events` | `id`, `project_id`, `actor_user_id`, `api_key_id`, `channel`(16), `action`(64), `target_kind`(64), `target_id`(64), `summary`(2000), `created_at` | `projects.id`, `users.id`, `api_keys.id`（均可空） | `ck_audit_events_channel`：`channel IN ('web','mcp','cli','bootstrap','reset')`；仅追加写 |

#### 2.2.2 溯源主链、构建与版本表（11 张）

| 表名 | 核心字段 | 外键 | CHECK / UNIQUE 约束与索引 |
| --- | --- | --- | --- |
| `code_counters` | `project_id`, `entity_kind`(32)（联合主键）, `next_value` | `projects.id` | `uq_code_counters_project_kind`；`ck_code_counters_next_value`：`next_value >= 1` |
| `raw_requirements` | `id`, `project_id`, `code`(32), `title`(300), `source`(200), `status`(32), `version`, `created_by`, `created_at`, `updated_at` | `projects.id`, `users.id` | `uq_raw_requirements_project_code`；`ck_raw_requirements_status`：`captured/accepted/rejected/superseded`；`version >= 1`；索引 `project_id`, `code` |
| `prd_items` | `id`, `project_id`, `code`, `title`, `acceptance_md`(Text), `status`, `version`, `created_by`, `created_at`, `updated_at` | `projects.id`, `users.id` | `uq_prd_items_project_code`；`ck_prd_items_status`：`draft/ready/needs_revision/superseded`；`version >= 1` |
| `ui_specs` | `id`, `project_id`, `prd_item_id`, `code`, `title`, `status`, `version`, `created_by`, `created_at`, `updated_at` | `projects.id`, `prd_items.id`, `users.id` | `uq_ui_specs_project_code`；`ck_ui_specs_status`：`draft/ready/needs_revision/superseded`；`version >= 1`；索引 `prd_item_id` |
| `ui_spec_images` | `id`, `ui_spec_id`, `path`(500), `sha256`(64), `caption`(300), `sort_order`, `created_at` | `ui_specs.id` | `ck_ui_spec_images_sort_order`：`sort_order >= 0`；索引 `ui_spec_id` |
| `system_designs` | `id`, `project_id`, `code`, `title`, `kind`(32), `status`, `version`, `created_by`, `created_at`, `updated_at` | `projects.id`, `users.id` | `uq_system_designs_project_code`；`ck_system_designs_kind`：`architecture/module/api_contract/data_model/ui_token_mapping`；`ck_system_designs_status`：`draft/approved/needs_revision/superseded` |
| `dev_tasks` | `id`, `project_id`, `code`, `title`, `assignee_id`, `origin`(16), `source_feedback_id`, `status`, `version`, `created_by`, `created_at`, `updated_at` | `projects.id`, `users.id`, `test_feedbacks.id` | `uq_dev_tasks_project_code`；`uq_dev_tasks_source_feedback`（UNIQUE，保证每条反馈至多衍生 1 条自动修复任务）；`ck_dev_tasks_origin`：`planned/feedback`；`ck_dev_tasks_origin_feedback`：`planned` 必空、`feedback` 必非空；`ck_dev_tasks_status`：`todo/in_progress/blocked/in_review/done/cancelled` |
| `test_cases` | `id`, `project_id`, `code`, `title`, `steps_md`(Text), `expected_md`(Text), `last_result`(16), `last_run_id`, `status`, `version`, `created_by`, `created_at`, `updated_at` | `projects.id`, `users.id`, `test_runs.id` | `uq_test_cases_project_code`；`ck_test_cases_status`：`draft/ready/deprecated`；`ck_test_cases_last_result`：`untested/passed/failed/blocked`；`ck_test_cases_passed_requires_run`：`last_result <> 'passed' OR last_run_id IS NOT NULL` |
| `builds` | `id`, `project_id`, `build_ref`(200), `env_url`(500), `is_baseline`, `notes_md`(Text), `registered_by`, `created_at` | `projects.id`, `users.id` | `uq_builds_project_build_ref`；部分唯一索引 `uq_builds_one_baseline_per_project`（`WHERE is_baseline IS TRUE`，每项目至多一个基线构建） |
| `revisions` | `id`, `entity_kind`(32), `entity_id`, `version`, `title`(300), `body_md`(Text), `author_id`, `change_note`(500), `created_at` | `users.id` | `uq_revisions_entity_version(entity_kind, entity_id, version)`；`ck_revisions_version`：`version >= 1`；`ck_revisions_entity_kind`：限定 6 类主链产物 |
| `trace_links` | `id`, `project_id`, `from_kind`(32), `from_id`, `to_kind`(32), `to_id`, `rel`(32), `created_by`, `created_at` | `projects.id`, `users.id` | `uq_trace_links_edge(from_kind, from_id, to_kind, to_id, rel)`；`ck_trace_links_rel`（8 种关系）；`ck_trace_links_from_kind` / `to_kind`；`ck_trace_links_rel_ends`（按 `CASE rel` 强约束 `reports`/`addresses` 端点） |

#### 2.2.3 QA 闭环与变更影响表（7 张）

| 表名 | 核心字段 | 外键 | CHECK / UNIQUE 约束与索引 |
| --- | --- | --- | --- |
| `test_runs` | `id`, `project_id`, `code`, `build_id`, `baseline_build_id`, `summary_md`(Text), `submitted_by`, `idempotency_key`(200), `created_at` | `projects.id`, `builds.id`（2 个）, `users.id` | `uq_test_runs_project_code`；`uq_test_runs_idempotency(project_id, idempotency_key)` |
| `test_run_results` | `id`, `test_run_id`, `test_case_id`, `result`(16), `note_md`(Text) | `test_runs.id`, `test_cases.id` | `uq_test_run_results_case(test_run_id, test_case_id)`；`ck_test_run_results_result`：`passed/failed/blocked` |
| `test_feedbacks` | `id`, `project_id`, `code`, `title`, `category`(16), `status`(16), `severity`(16), `baseline`(16), `build_id`, `baseline_build_id`, `verify_build_id`, `repro_steps`(JSONB), `expected`(Text), `actual`(Text), `duplicate_of_id`, `reject_reason`(Text), `test_case_id`, `test_run_id`, `submitted_by`, `idempotency_key`, `version`, `created_at`, `updated_at` | `projects.id`, `builds.id`（3 个）, `test_feedbacks.id`, `test_cases.id`, `test_runs.id`, `users.id` | `uq_test_feedbacks_project_code`；`uq_test_feedbacks_idempotency`；`uq_test_feedbacks_id_category(id, category)`（供子表复合外键引用）；`ck_test_feedbacks_category`；`ck_test_feedbacks_status`（`CASE status` 强绑定 `status` 与 `category` 合法组合）；`ck_test_feedbacks_duplicate`（`duplicate` 与 `duplicate_of_id` 双向充要）；`ck_test_feedbacks_not_own_duplicate`；`ck_test_feedbacks_rejected`（`rejected` 与非空 `reject_reason` 双向充要）；`ck_test_feedbacks_verify_build`（`verified`/`reopened` 必填 `verify_build_id`）；`ck_test_feedbacks_description`（`jsonb_array_length(repro_steps) > 0` 且 `expected`/`actual` 非空） |
| `test_feedback_targets` | `feedback_id`, `target_kind`(32), `target_id`（联合主键）, `category`(16), `routed_version` | 复合外键 `fk_test_feedback_targets_feedback_category(feedback_id, category) -> test_feedbacks(id, category)` | `ck_test_feedback_targets_kind`：`prd_design` 仅允许 `prd_item`/`ui_spec`，`code_impl` 仅允许 `system_design`/`dev_task`；`routed_version >= 1` |
| `evidences` | `id`, `project_id`, `code`, `test_run_id`, `test_run_result_id`, `feedback_id`, `kind`(16), `path`(500), `sha256`(64), `size`(BigInteger), `uploaded_by`, `created_at` | `projects.id`, `test_runs.id`, `test_run_results.id`, `test_feedbacks.id`, `users.id` | `uq_evidences_project_code`；`ck_evidences_single_owner`：`num_nonnulls(test_run_id, test_run_result_id, feedback_id) <= 1`；`ck_evidences_kind`：`screenshot/log/recording/output`；`ck_evidences_size`：`size > 0` |
| `impact_flags` | `id`, `project_id`, `code`, `source_kind`(16), `source_id`, `source_version`, `entity_kind`(32), `entity_id`, `reason`(Text), `resolution`(16), `resolution_reason`(Text), `acked_by`, `acked_at`, `created_at` | `projects.id`, `users.id` | `uq_impact_flags_project_code`；`uq_impact_flags_source_entity(source_kind, source_id, source_version, entity_kind, entity_id)`；`ck_impact_flags_source`：`feedback/revision`；`ck_impact_flags_entity_kind`；`ck_impact_flags_resolution`：`no_code_change/linked_tasks`；`ck_impact_flags_acked_resolution`：`(acked_at IS NULL) = (resolution IS NULL)`；`ck_impact_flags_reason`：`no_code_change` 必填非空 `resolution_reason`；索引 `ix_impact_flags_entity(entity_kind, entity_id)` |
| `impact_flag_tasks` | `impact_flag_id`, `dev_task_id`（联合主键） | `impact_flags.id`, `dev_tasks.id` | 关联 `linked_tasks` 确认的下游修复任务 |

### 2.3 核心实体 ER 图

```mermaid
erDiagram
  projects ||--o{ project_members : has
  users ||--o{ project_members : joins
  users ||--o{ api_keys : owns
  api_keys ||--o{ web_sessions : spawns
  projects ||--o{ code_counters : allocates
  projects ||--o{ raw_requirements : contains
  projects ||--o{ prd_items : contains
  prd_items ||--o{ ui_specs : owns
  ui_specs ||--o{ ui_spec_images : attaches
  projects ||--o{ system_designs : contains
  projects ||--o{ dev_tasks : contains
  projects ||--o{ test_cases : contains
  projects ||--o{ builds : registers
  projects ||--o{ trace_links : graphs
  builds ||--o{ test_runs : tested_by
  test_runs ||--o{ test_run_results : records
  test_cases ||--o{ test_run_results : evaluated_in
  test_runs ||--o{ evidences : owns_at_most_one
  test_run_results ||--o{ evidences : owns_at_most_one
  test_feedbacks ||--o{ evidences : owns_at_most_one
  test_feedbacks ||--o{ test_feedback_targets : routes_to
  test_feedbacks |o--o| dev_tasks : generates_fix_task
  projects ||--o{ impact_flags : raises
  impact_flags ||--o{ impact_flag_tasks : links
  dev_tasks ||--o{ impact_flag_tasks : fulfills
```

### 2.4 并发编号分配、乐观锁与修订版本机制

1. **项目内并发安全业务编号（`backend/vcl/services/codes.py`）**：
   - 各实体编号前缀：`REQ`、`PRD`、`UIS`、`DES`、`TASK`、`TC`、`RUN`、`FB`、`EV`、`IMP`（三位数零填充，如 `PRD-007`）。
   - `next_code()` 使用单条 PostgreSQL `INSERT INTO code_counters ... VALUES (..., 2) ON CONFLICT (project_id, entity_kind) DO UPDATE SET next_value = code_counters.next_value + 1 RETURNING next_value`，再减 1 格式化。原子 UPSERT 保证高并发创建绝不撞号，也不依赖全局序列。
2. **悲观行锁 + 乐观锁双保险（`backend/vcl/services/locking.py`、`artifacts.py`）**：
   - 更新 6 类主链产物时，调用方必须提供 `expected_version`（缺失返回 `VALIDATION_ERROR`）。
   - 服务层先通过 `lock_row(session, model, id)` 执行 `SELECT ... FOR UPDATE`（`populate_existing=True` 丢弃锁前缓存），再比对 `int(expected) != entity.version`；不一致时抛出 `ErrorCode.VERSION_CONFLICT`（HTTP `409`，CLI 退出码 `5`），并在错误体中附带 `current_version` 与 `artifact_code`。
   - 幂等提交（`TestRun`、`TestFeedback`）在 `find_by_idempotency_key()` 中先对 `projects` 行加 `FOR KEY SHARE` 锁再查 `(project_id, idempotency_key)`，确保并发重试排队命中首条记录而不触发唯一键异常。
3. **版本快照与统一 Diff（`backend/vcl/services/revisions.py`）**：
   - 6 类主链产物不在主表存正文 `body_md`，每次创建（`version=1`）或修订（`version += 1`）均向 `revisions` 表追加一条不可变快照，含 `title`、`body_md`、`author_id`、`change_note`。
   - `get_revision_diff()` 通过标准库 `difflib.unified_diff` 按行生成 `<code>@v<from>` → `<code>@v<to>` 的 Unified Diff 文本，同时返回 `from_title`、`to_title`、`change_note` 与 `resolved` 元数据。

### 2.5 本地文件持久化（`VCL_DATA_DIR`）

- 默认存储根目录为 `VCL_DATA_DIR`（`Settings.data_dir`，本地默认 `data`，生产 `/etc/vc-link/vc-link.env` 配置为 `/var/lib/vc-link`，由 systemd `StateDirectory=vc-link` 自动创建）。
- **UI 规范示例图（`services/images.py`）**：
  - 存储路径：`<VCL_DATA_DIR>/ui-spec-images/<project_id>/<ui_spec_id>/<image_id>_<safe_name>`。
  - 写入前计算 SHA-256 摘要并自增 `sort_order`；MCP 通道限制 `<= 2 MB`（超限返回 `PAYLOAD_TOO_LARGE`）。
- **运行级证据（`services/evidence.py`）**：
  - 存储路径：`<VCL_DATA_DIR>/evidence/<project_id>/<evidence_id>_<safe_name>`（文件名经正则清洗并截断保留后 50 字符以保扩展名安全）。
  - 流式按 1 MB 分块（`_CHUNK = 1024 * 1024`）落盘同时计算 SHA-256 与 `size`；若空文件或数据库写入异常，立即 `unlink(missing_ok=True)` 防止孤儿文件。
  - **单归属约束**：数据库 `ck_evidences_single_owner`（`num_nonnulls(test_run_id, test_run_result_id, feedback_id) <= 1`）与服务层 `lock_evidence()` + `claim_evidence()` 共同保证每条 `Evidence` 只能被认领一次，防止跨运行/跨反馈复用旧证据造假。

---

## 第 3 章 认证、4 角色 RBAC 与审计日志设计

### 3.1 API Key 格式、哈希存储与防时序侧信道

核实自 `backend/vcl/domain/keys.py` 与 `backend/vcl/services/auth.py`：

- **统一明文格式**：`vcl_<8-char-prefix>_<32-byte-base64url-secret>`，正则 `^vcl_([A-Za-z0-9]{8})_([A-Za-z0-9_-]+)$`。`prefix` 从小写字母与数字（36 字符表）通过 `secrets.choice` 随机生成，冲突时最多重试 8 次；`secret` 由 `secrets.token_urlsafe(32)` 生成。
- **单向存储**：`api_keys` 仅存 `prefix`（唯一索引）与整串明文的 SHA-256 十六进制摘要 `secret_hash`（64 字符），**明文仅在签发响应中返回一次**。
- **常量时间比对**：`authenticate_api_key()` 在前缀未命中时仍使用预计算的 `_DUMMY_HASH` 执行 `hmac.compare_digest(stored_hash, candidate_hash)`，避免通过响应时延枚举有效前缀。
- **状态检查顺序**：签名校验 → `revoked_at`（`KEY_REVOKED`）→ `expires_at <= now`（`KEY_EXPIRED`）→ 用户存在性 → `user.status != 'active'`（`USER_DISABLED`）；校验通过后更新 `last_used_at` 与 `last_channel`。

### 3.2 三端鉴权与 CSRF 防护

1. **REST Bearer（`adapters/api/deps.py`）**：解析 `Authorization: Bearer vcl_...`，按 `X-VCL-Channel` 或 `User-Agent: vcl-cli/...` 识别 `KeyChannel`（默认 `cli`）。
2. **Web HttpOnly Cookie + CSRF `Origin` 校验（`services/web_auth.py`、`adapters/api/app.py`）**：
   - `POST /api/v1/auth/login` 校验 Key 后生成 32 字节随机 Session Token，仅将 SHA-256 存入 `web_sessions.id_hash`，有效期 `VCL_SESSION_TTL_HOURS`（默认 12 小时），通过 `Set-Cookie: vcl_session=<token>; HttpOnly; SameSite=Lax; Secure(当 https 或 X-Forwarded-Proto=https)` 下发。
   - 吊销 API Key（`services/keys.py:revoke_key`）时，同步将关联的所有未吊销 `web_sessions.revoked_at` 置为当前时间，实现 Web 会话立即失效；后续请求校验优先识别 `api_key.revoked_at` 并返回 `KEY_REVOKED`。
   - **CSRF 同源校验**：对所有 Cookie 鉴权的非安全方法（非 `GET`/`HEAD`/`OPTIONS`），`require_csrf_origin()` 强制要求存在 `Origin` 请求头，且其 `scheme://netloc` 必须严格等于 `request.base_url` 对应的源站，否则返回 `CSRF_REJECTED`（HTTP `403`）。正因如此，Nginx 模板 `deploy/nginx-vc-link.conf` 必须转发 `proxy_set_header Host $http_host;`（而非会丢弃非默认端口的 `$host`），否则非 80/443 端口（如本地 `127.0.0.1:8080` 或 E2E `127.0.0.1:8180`）的同源比对会误拒。
3. **FastMCP `/mcp` 入口中间件鉴权（`adapters/mcp/auth.py`、`runtime.py`）**：
   - `McpAuthMiddleware` 拦截所有指向 `/mcp` 的 HTTP 请求（放行 `OPTIONS`），在 MCP 握手之前即调用 `authenticate_api_key(..., channel=KeyChannel.MCP, audit_action="mcp.auth")`，无效/吊销/过期 Key 直接返回统一 JSON 错误体（401/403），并把入口握手审计为 `mcp.auth`（与工具层 `whoami` 的 `auth.whoami` 区分）。
   - 工具执行时 `runtime.run()` 再次从 HTTP Header 提取 `Authorization` 构建请求级 `Session` 与 `Principal`，确保每次工具调用在独立事务中提交或回滚。

### 3.3 本地引导与防锁死机制

- **`vcl-admin bootstrap --name "<name>"`**：在 `services/admin.py:bootstrap_admin()` 中检查 `SELECT COUNT(*) FROM users`，只要已存在任意用户即抛出 `BOOTSTRAP_REFUSED`（退出码 `7`），防止生产误操作覆盖。空库时创建首个 `admin` 与标签为 `bootstrap` 的初始 Key，审计通道记为 `bootstrap`（`action="admin.bootstrap"`）。
- **`vcl-admin reset-key --name "<name>"`**：仅为已存在且 `active` 的 `admin` 签发标签为 `reset` 的新 Key（**不吊销旧 Key**），审计通道记为 `reset`（`action="admin.reset_key"`）。
- **最后活跃超管与最后一把活跃 Key 防锁死**：
  - 吊销 Key 时（`services/keys.py:_would_lock_out_last_admin()`）：若目标用户是系统唯一 `active` 超管，且该 Key 是其唯一未吊销、未过期的 Key，则拒绝并返回 `LAST_ADMIN_KEY`（HTTP `409`，CLI 退出码 `7`）。
  - 变更角色或停用用户时（`services/projects.py`）：若操作会导致系统中不存在任何 `active` 超管，拒绝并返回 `LAST_ADMIN`（HTTP `409`，CLI 退出码 `7`）。

### 3.4 4 角色权限矩阵与项目级隔离

所有权限检查集中在 `backend/vcl/domain/rbac.py`（共 20 个 `Operation`），各适配层不再重复编写角色判断：

| Operation（操作枚举） | `admin` | `pm` | `dev` | `qa` | 附加细粒度约束 |
| --- | :---: | :---: | :---: | :---: | --- |
| `manage_projects` / `manage_keys` / `view_audit` | ✓ | — | — | — | 仅超管 |
| `read_project` / `read_reports` / `view_inbox` | ✓ | ✓ | ✓ | ✓ | 非超管仅限其所属 `ProjectMember` 项目 |
| `write_pm_artifacts`（`REQ`/`PRD`/`UIS` + 示例图） | ✓ | ✓ | — | — | 归档项目拒绝写入（`PROJECT_ARCHIVED`） |
| `write_system_design` / `write_dev_task` / `register_build` | ✓ | — | ✓ | — | 同上 |
| `write_test_case` / `upload_evidence` / `submit_test_run` / `submit_feedback` / `verify_feedback` | ✓ | — | — | ✓ | 同上 |
| `link_trace` | ✓ | ✓ | ✓ | ✓ | **至少对一端实体拥有写权限**（`_require_one_end_write`） |
| `triage_feedback` | ✓ | ✓ | ✓ | ✓ | 仅当前 `handler_role`（或 `admin`）可执行分流/关闭 |
| `resolve_pm_feedback` | ✓ | ✓ | — | — | 对应 `prd_design` 类别反馈 |
| `resolve_dev_feedback` | ✓ | — | ✓ | — | 对应 `code_impl` 类别反馈 |
| `ack_impact` | ✓ | ✓ | ✓ | ✓ | 仅受影响实体的归属角色（`owner_role`）或 `admin` 可确认 |

**项目级隔离**：系统不设 `ApiKeyProject` 中间表，API Key 直接继承其所属用户在 `project_members` 中的项目成员身份（`auth.py:_projects_for_user`）；`admin` 拥有全部项目访问权，其余角色访问非成员项目统一由 `services/access.py:require_project()` 拒绝。

### 3.5 Append-Only 审计与登录失败独立事务落盘

- `audit_events` 为只追加表（`services/audit.py` 仅提供 `record_audit()` 与 `audit_as()`，无任何修改/删除接口），记录 `channel`、`action`、`actor_user_id`、`api_key_id`、`project_id`、`target_kind`、`target_id`、`summary`、`created_at`。
- **登录失败审计与连接池防耗尽设计（`services/web_auth.py:login_with_api_key`，PR #5 修复基线）**：
  - 正常请求事务在 FastAPI `get_session()`（`scope="function"`）中于异常抛出时统一回滚；若直接在请求 `session` 内写 `auth.login_failed`，会被外层回滚吞掉。
  - 若不先释放当前请求持有的数据库连接就直接开启第二个 `session_scope()`，并发登录失败会使单个请求同时占用 2 条连接，在默认连接池下存在**连接池自死锁/耗尽**风险。
  - 因此 `login_with_api_key()` 在捕获 `DomainError` 后，**先调用 `session.rollback()` 归还当前请求事务的连接**，再开启独立的 `with session_scope() as audit_session:` 写入 `action="auth.login_failed"` 并提交，最后重新抛出原 `DomainError` 返回 401/403。

```mermaid
sequenceDiagram
  autonumber
  participant B as Web 浏览器
  participant API as FastAPI /api/v1/auth/login
  participant S1 as 请求 Session (get_session)
  participant S2 as 独立 Session (session_scope)
  participant DB as PostgreSQL

  B->>API: POST /api/v1/auth/login { api_key }
  API->>S1: authenticate_api_key(channel=WEB)
  S1->>DB: SELECT api_keys WHERE prefix = ?
  alt Key 无效 / 已吊销 / 已过期 / 用户停用
    S1-->>API: 抛出 DomainError (UNAUTHENTICATED / KEY_REVOKED 等)
    Note over API,S1: 先回滚并释放请求连接，防止单请求双连接耗尽连接池
    API->>S1: session.rollback()
    API->>S2: with session_scope()
    S2->>DB: INSERT INTO audit_events (channel='web', action='auth.login_failed', ...)
    S2->>DB: COMMIT
    API-->>B: HTTP 401/403 { "error": { "code", "message", "hint" } }
  else 认证通过
    S1->>DB: UPDATE api_keys SET last_used_at, last_channel='web'
    S1->>DB: INSERT INTO web_sessions (id_hash=SHA256(token), ...)
    S1->>DB: INSERT INTO audit_events (channel='web', action='auth.login', ...)
    S1->>DB: COMMIT (scope="function" 在返回响应前提交)
    API-->>B: HTTP 200 + Set-Cookie: vcl_session=<token>; HttpOnly; SameSite=Lax
  end
```

---

## 第 4 章 核心领域机制设计

### 4.1 `ref` 编号/名称双模式解析（`domain/refs.py`、`services/refs.py`）

为兼顾 AI Agent 与人类工程师的输入习惯，几乎所有读写接口都接受 `ref` 参数，并在项目内按以下三级优先级解析（**不依赖 `pg_trgm` 扩展**，仅使用标准 SQL `LOWER()` 与带转义的 `ILIKE`）：

1. **精确编号匹配（`match="code"`）**：`LOWER(code) = LOWER(query)`。支持全部 10 类实体（含无标题的 `test_run`、`evidence`、`impact_flag`）。
2. **精确标题匹配（`match="title"`）**：仅当编号未命中时，对 7 类有标题实体执行 `LOWER(title) = LOWER(query)`。
3. **子串包含匹配（`match="substring"`）**：仅当前两级未命中时，使用 `escape_like()` 转义 `\`、`%`、`_` 后执行 `title ILIKE '%<escaped>%' ESCAPE '\'`。

**读写策略真值表（`decide_match()`）**：

| 命中层级与数量 | `RefIntent.READ`（只读查询） | `RefIntent.WRITE`（变更/建边/分流） |
| --- | --- | --- |
| 精确 `code` 命中 1 条 | 通过（`match="code"`） | 通过（`match="code"`） |
| 精确 `code` 命中 `>1` 条 | 拒绝：`AMBIGUOUS_REF`（最多 5 条候选） | 拒绝：`AMBIGUOUS_REF`（最多 5 条候选） |
| 精确 `title` 命中 1 条 | 通过（`match="title"`） | 通过（`match="title"`） |
| 精确 `title` 命中 `>1` 条 | 拒绝：`AMBIGUOUS_REF`（最多 5 条候选） | 拒绝：`AMBIGUOUS_REF`（最多 5 条候选） |
| `substring` 命中 1 条 | **通过**（`match="substring"`） | **拒绝：`AMBIGUOUS_REF`**（写操作严禁模糊子串落库） |
| `substring` 命中 `>1` 条 | 拒绝：`AMBIGUOUS_REF`（按 `updated_at` 倒序返回最多 5 条候选） | 拒绝：`AMBIGUOUS_REF`（同左） |
| 全部未命中 | 拒绝：`NOT_FOUND` | 拒绝：`NOT_FOUND` |

所有成功解析的响应均附带 `resolved: { ref, code, title, match, kind }` 元数据，便于调用方回显或二次确认。

### 4.2 `TraceLink` 关系模型、溯源链与任务上下文

- **关系类型与端点规则（`domain/trace_rules.py`）**：
  - 主链 6 类产物间允许 6 种关系：`derives`、`specifies`、`constrains`、`designs`、`implements`、`verifies`。
  - 反馈专属 2 种关系：`reports` 仅允许 `test_run` 或 `test_case` → `test_feedback`；`addresses` 仅允许 `dev_task` → `test_feedback`。数据库 `ck_trace_links_rel_ends` 与领域层 `require_valid_ends()` 双重校验。
- **同项目与单端写权限校验**：`link_trace()` 与 `unlink_trace()` 均在目标项目内以 `RefIntent.WRITE` 解析两端（天然保证同项目），并通过 `_require_one_end_write()` 要求调用方至少对一端拥有写权限（例如 QA 可建 `TC verifies PRD`，但不可建 `DES implements PRD`）。
- **方向归一化（`services/links.py:downstream_edges()`）**：主链顺序固定为 `raw_requirement(0) < prd_item(1) < ui_spec(2) < system_design(3) < dev_task(4) < test_case(5)`。即使建边时写成 `TASK implements DES`，影响传播图也会按 `points_downstream()` 归一化为 `(upstream, downstream)`，防止反向建边绕过变更传播与落地门禁。
- **图谱查询（`services/trace.py`、`lineage.py`）**：
  - `get_trace_chain`：从任意实体出发双向 BFS 遍历连通分量，返回全量 `nodes` 与 `edges`。
  - `get_task_context`：以某 `DevTask` 为中心，一次性聚合任务本体、关联上游 `RawRequirement`/`PRDItem`/`UISpec`（含示例图列表）/`SystemDesign`、关联 `TestCase`（含 `latest_result`）、未关闭 `TestFeedback`、未确认 `ImpactFlag` 与最近 5 条修订记录，供研发与 Agent 单次调用获取完整上下文。

### 4.3 `Evidence` 双通道上传与结构化 `TestRun`

1. **双通道限制**：
   - **REST / CLI `multipart/form-data`**（`POST /api/v1/evidence`）：流式写入本地磁盘，受 Nginx `client_max_body_size 500m` 控制，支持大体积录屏与完整日志。
   - **MCP `upload_evidence`**（`services/evidence.py:upload_evidence_inline()`）：仅接受文本或 Base64 小图，硬上限 `MCP_EVIDENCE_LIMIT = 2 * 1024 * 1024`（2 MB），超限抛出 `PAYLOAD_TOO_LARGE`（HTTP `413`）并提示改用 `vcl evidence upload`。
2. **结构化 `TestRun` / `TestRunResult`（`services/runs.py`）**：
   - **基线可空**：`baseline_for()` 优先取显式 `baseline_ref`，否则取项目当前 `is_baseline=True` 的构建；首测尚无基线时允许 `baseline_build_id = None`。
   - **强证据校验**：运行级 `evidence_ids` 必填；每条 `results` 中若 `result` 为 `failed` 或 `blocked`，该条用例结果也**必须绑定独立证据**，否则抛出 `EVIDENCE_REQUIRED`（HTTP `422`）。
   - **唯一可置 `passed` 路径**：`services/artifacts.py:upsert_test_case()` 显式拒绝直接将 `last_result` 设为 `passed`（抛出 `INVALID_STATE`）；数据库 `ck_test_cases_passed_requires_run` 兜底要求 `last_result='passed'` 必有 `last_run_id`。仅 `submit_test_run()` 在按 `case.id` 升序加行锁（防并发死锁）后回写 `TestCase.last_result` 与 `TestCase.last_run_id`。
   - **幂等键**：支持 `idempotency_key`，同项目重复提交返回既有运行报告与 `created: false`。

### 4.4 `TestFeedback` 双路径回流状态机与下游落地门禁

核心实现位于 `backend/vcl/domain/feedback.py`、`services/feedback.py` 与 `services/impact.py`：

1. **严格目标类别校验（`TARGET_KIND_MISMATCH`）**：
   - `prd_design` 仅允许指向 `prd_item` 或 `ui_spec`；`code_impl` 仅允许指向 `system_design` 或 `dev_task`。
   - 领域层 `_resolve_targets()` 校验不通过抛出 `TARGET_KIND_MISMATCH`（HTTP `422`，CLI 退出码 `2`）；数据库层通过复合外键 `(feedback_id, category)` + `ck_test_feedback_targets_kind` 双重锁死。
2. **双路径分流副作用（`_apply_routing()`）**：
   - **`prd_design` → `routed_pm`**：锁定每个目标 `PRDItem`/`UISpec`，记录 `TestFeedbackTarget.routed_version = entity.version`，将目标状态置为 `needs_revision`，并沿归一化下游图向所有可达的 `system_design`、`dev_task`、`test_case` 批量写入 `ImpactFlag`（`source_kind="feedback"`，`source_version=feedback.version`）。
   - **`code_impl` → `routed_dev`**：调用 `_ensure_fix_task()` 幂等保障至少存在 1 条未完结修复任务——若已有本反馈自动生成的 `DevTask` 且处于 `done`/`cancelled`，则重开为 `todo`（版本 +1 并追加 `Revision`）；若不存在且无其他未完结 `addresses` 任务，则创建 `origin="feedback"`、`source_feedback_id=feedback.id`（继承目标任务 `assignee_id`）的修复任务并建立 `addresses` 边。
3. **直改修订源传播（`services/artifacts.py:_upsert()`）**：PM 直接修订任意 `PRDItem` 或 `UISpec` 时，同样触发 `raise_flags(..., source=ImpactSource.REVISION, source_id=entity.id, source_version=entity.version)`，向所有下游产物发出影响标记。
4. **`triage` 合法出口与副作用撤销（`triage_test_feedback()`）**：
   - 仅 `submitted`/`routed_pm`/`routed_dev`/`reopened` 状态且当前 `handler_role`（或 `admin`）可执行，三选一互斥决策：
     - `duplicate`：指定 `duplicate_of`（禁止自指或指向另一个 duplicate），撤销未确认副作用后置 `duplicate`。
     - `rejected`：必填非空 `reason`，撤销未确认副作用后置 `rejected`。
     - 改分流（`prd_design` ↔ `code_impl` 或变更 targets）：先执行 `_undo_routing()`——自动关闭本反馈尚未人工确认的 `ImpactFlag`（`acked_by=None`，`resolution="no_code_change"`），若自动生成的修复任务仍为 `todo` 则置为 `cancelled`（已开工的任务与已确认的标记均保留）；再重新执行 `_reclassify()` 与 `_apply_routing()`。
5. **`ack_impact` 与下游落地门禁（`GATE_NOT_SATISFIED`）**：
   - 受影响产物的归属角色（或 `admin`）调用 `ack_impact`，二选一：`no_code_change`（必填 `reason`）或 `linked_tasks`（必填 `task_refs`，写入 `impact_flag_tasks`；若为反馈源同时自动建立 `TASK -addresses-> FB` 边）。
   - 调用 `resolve_test_feedback()` 标记 `fixed` 时强制检查门禁，任一项未满足即抛出 `GATE_NOT_SATISFIED`（HTTP `409`，CLI 退出码 `7`）并列出完整 `unmet` 清单：
     - **`prd_design` 门禁（`_prd_design_gate`）**：① 每个目标产物 `entity.version > target.routed_version`（`target_revised`）；② 每个目标产物 `status == 'ready'`（`target_ready`）；③ 该反馈所有 `ImpactFlag` 已确认（`impact_acknowledged`）；④ 所有关联 `DevTask`（含 `addresses` 与 `impact_flag_tasks`）状态为 `done` 或 `cancelled`（`task_finished`）。
     - **`code_impl` 门禁（`_code_impl_gate`）**：至少存在 1 条关联修复任务，且全部修复任务状态必须为 `done`（`task_finished`）。
6. **`verify_test_feedback` 与 `reopened` 全量回弹**：
   - 仅 `fixed` 状态可由 `qa`/`admin` 验收，必填 `build_ref` 与新运行证据 `evidence_ids`（绑定至该反馈）。
   - `result="pass"` → 置 `verified` 并自动关闭残留未确认影响标记。
   - `result="fail"` → 置 `reopened`（`version += 1`）并**再次执行 `_apply_routing()`**：对 `prd_design` 刷新 `routed_version`、重新置目标 `needs_revision` 并以新 `source_version` 发出新一轮 `ImpactFlag`；对 `code_impl` 自动重开或新建修复任务。

```mermaid
stateDiagram-v2
  [*] --> submitted : submit_test_feedback (unclassified, 必填证据)
  [*] --> routed_pm : submit_test_feedback (prd_design + PRD/UIS)
  [*] --> routed_dev : submit_test_feedback (code_impl + DES/TASK)

  submitted --> routed_pm : route / triage (prd_design)
  submitted --> routed_dev : route / triage (code_impl)
  submitted --> duplicate : triage (--duplicate-of)
  submitted --> rejected : triage (--reject --reason)

  routed_pm --> routed_dev : triage 改分流 (撤销未确认 Flag)
  routed_dev --> routed_pm : triage 改分流 (取消未开工 todo 任务)
  routed_pm --> duplicate : triage
  routed_pm --> rejected : triage
  routed_dev --> duplicate : triage
  routed_dev --> rejected : triage

  routed_pm --> fixed : PM resolve [门禁: 目标已修订且ready + 全Flag已ack + 关联任务done/cancelled]
  routed_dev --> fixed : Dev resolve [门禁: 至少1条修复任务且全done]

  fixed --> verified : QA verify (pass + build_ref + 证据)
  fixed --> reopened : QA verify (fail + build_ref + 证据; 全量回弹副作用)

  reopened --> fixed : PM/Dev 再次通过门禁 resolve
  reopened --> duplicate : triage
  reopened --> rejected : triage

  verified --> [*]
  duplicate --> [*]
  rejected --> [*]
```

### 4.5 四角色 `my_inbox` 聚合规则（`backend/vcl/services/inbox.py`）

`my_inbox()` 仅扫描 `status = 'active'` 且调用方有权访问的项目，且**仅返回至少存在 1 条待办的项目**：

| 角色 | `feedback`（待处理反馈） | `impact_flags`（待确认影响标记） | `dev_tasks`（未完成任务） |
| --- | --- | --- | --- |
| `pm` | `status IN (routed_pm, reopened)` 且 `category = prd_design` | 归属 PM 的未确认 `ImpactFlag` | `[]` |
| `dev` | `status IN (routed_dev, reopened)` 且 `category = code_impl` | 归属 Dev（`system_design`/`dev_task`）的未确认 `ImpactFlag` | `assignee_id == 本人` 且 `status IN (todo, in_progress, blocked, in_review)` |
| `qa` | `status = submitted`（待分流）或 `status = fixed`（待验收） | 归属 QA（`test_case`）的未确认 `ImpactFlag` | `[]` |
| `admin` | 按 `by_role: { pm, dev, qa }` 聚合展示全部项目下三个工作角色的待办；其中 `dev_tasks` 展示所有人的未完成任务 | 同左，按角色分组 | 所有成员未完成任务 |

---

## 第 5 章 多端接口与前端架构设计

### 5.1 REST API `/api/v1` 全量端点分组表（57 个端点）

所有端点核实自 `backend/vcl/adapters/api/app.py`（36 个）、`browse.py`（5 个）与 `qa.py`（16 个）。所有失败响应均由 `domain_error_handler` 与 `request_validation_handler` 统一封装为：

```json
{
  "error": {
    "code": "GATE_NOT_SATISFIED",
    "message": "FB-001 cannot be marked fixed: 1 item(s) are not finished",
    "hint": "Finish every item under unmet, then resolve again.",
    "unmet": [{ "condition": "task_finished", "code": "TASK-030", "reason": "status is todo; needs done or cancelled" }]
  }
}
```

| 分组（Tag） | 所在文件 | 端点列表（Method + Path） |
| --- | --- | --- |
| `health`（1） | `app.py` | `GET /health` |
| `auth`（3） | `app.py` | `GET /api/v1/auth/whoami`、`POST /api/v1/auth/login`、`POST /api/v1/auth/logout` |
| `projects` & `inbox`（3） | `app.py`, `browse.py` | `GET /api/v1/projects`、`GET /api/v1/projects/people`、`GET /api/v1/inbox` |
| `admin`（11） | `app.py` | `POST /api/v1/admin/projects`、`POST /api/v1/admin/projects/archive`、`POST /api/v1/admin/members`、`GET /api/v1/admin/members`、`POST /api/v1/admin/members/remove`、`GET /api/v1/admin/users`、`POST /api/v1/admin/users/role`、`POST /api/v1/admin/users/disable`、`POST /api/v1/admin/keys`、`GET /api/v1/admin/keys`、`POST /api/v1/admin/keys/revoke` |
| `artifacts`（13） | `app.py`, `browse.py` | `POST /api/v1/requirements`、`POST /api/v1/prd-items`、`POST /api/v1/ui-specs`、`POST /api/v1/system-designs`、`POST /api/v1/tasks`、`POST /api/v1/test-cases`、`GET /api/v1/artifacts`、`GET /api/v1/artifacts/list`、`GET /api/v1/ui-specs`、`POST /api/v1/ui-specs/images`、`POST /api/v1/ui-specs/images/mcp`、`GET /api/v1/ui-specs/images/content`、`GET /api/v1/tasks/context` |
| `refs` & `revisions`（4） | `app.py`, `browse.py` | `POST /api/v1/refs/resolve`、`POST /api/v1/search`、`GET /api/v1/revisions`、`GET /api/v1/revisions/diff` |
| `trace`（4） | `app.py`, `browse.py` | `POST /api/v1/trace/link`、`POST /api/v1/trace/unlink`、`GET /api/v1/trace/chain`、`GET /api/v1/trace/lineage` |
| `builds`（2） | `app.py` | `POST /api/v1/builds`、`GET /api/v1/builds` |
| `evidence`（4） | `qa.py` | `POST /api/v1/evidence`、`GET /api/v1/evidence`、`GET /api/v1/evidence/unattached`、`GET /api/v1/evidence/content` |
| `test-runs`（3） | `qa.py` | `POST /api/v1/test-runs`、`GET /api/v1/test-runs`、`GET /api/v1/test-runs/detail` |
| `feedback`（7） | `qa.py` | `POST /api/v1/feedback`、`GET /api/v1/feedback`、`GET /api/v1/feedback/detail`、`POST /api/v1/feedback/route`、`POST /api/v1/feedback/triage`、`POST /api/v1/feedback/resolve`、`POST /api/v1/feedback/verify` |
| `impact`（2） | `qa.py` | `GET /api/v1/impact-flags`、`POST /api/v1/impact-flags/ack` |

### 5.2 FastMCP `/mcp` 完整工具清单（34 个工具）与错误透传

FastMCP 实例名称为 `vc-link`，工具定义于 `backend/vcl/adapters/mcp/server.py`（20 个）与 `qa_tools.py`（14 个）：

| 类别 | 工具名（`@mcp.tool`） |
| --- | --- |
| 身份与待办（3） | `whoami`、`list_projects`、`my_inbox` |
| 解析、检索与上下文（6） | `resolve_ref`、`search_items`、`get_task_context`、`get_trace_chain`、`get_ui_spec`、`get_revision_diff` |
| 主链产物写入与溯源（9） | `upsert_raw_requirement`、`upsert_prd_item`、`upsert_ui_spec`、`upload_ui_spec_image`、`upsert_system_design`、`upsert_dev_task`、`upsert_test_case`、`link_trace`、`unlink_trace` |
| 构建管理（2） | `register_build`、`list_builds` |
| 证据与测试运行（5） | `upload_evidence`、`get_evidence`、`submit_test_run`、`list_test_runs`、`get_test_run` |
| 反馈状态机与影响标记（9） | `submit_test_feedback`、`list_test_feedback`、`get_test_feedback`、`route_test_feedback`、`triage_test_feedback`、`resolve_test_feedback`、`verify_test_feedback`、`list_impacted_items`、`ack_impact` |

**错误透传（`mcp/runtime.py:_tool_error()`）**：由于 MCP `ToolError` 仅承载纯文本，适配器将 `DomainError` 格式化为两行：首行 `<CODE>: <message>`，次行完整 JSON `{"error": exc.to_error_body()}`，从而无损透传 `hint`、`candidates`（歧义消解）与 `unmet`（落地门禁未满足项），供个人 AI Agent 自动纠偏重试。

### 5.3 OpenAPI → `frontend/src/api/schema.d.ts` 零漂移链路

`Makefile` 的 `schema-check` 目标（作为 `frontend-verify` 与 `make verify` 的前置步骤）执行以下确定性流程：

1. `uv run python scripts/export_openapi.py` 导出 FastAPI `app.openapi()` 至 `frontend/openapi.json`。
2. 备份现有 `frontend/src/api/schema.d.ts` 至 `/tmp/vcl-schema.d.ts`。
3. 运行 `npx openapi-typescript openapi.json -o src/api/schema.d.ts` 重新生成类型。
4. 运行 `diff -u /tmp/vcl-schema.d.ts frontend/src/api/schema.d.ts`；任何差异均会导致 CI 失败，彻底消除前后端接口漂移。

### 5.4 `vcl` 与 `vcl-admin` CLI 命令树与退出码契约

`vcl`（44 个子命令）与 `vcl-admin`（2 个子命令）均采用**完全非交互式设计**（绝不弹出交互式 prompt，缺失必填参数直接退出码 `2` 并给出示例）：

| 命令组 | 子命令清单 | 关键特性 |
| --- | --- | --- |
| 顶层与认证（4） | `vcl auth whoami`、`vcl project list`、`vcl inbox`、`vcl search` | 单项目成员可省略 `--project`（`project_or_only()` 自动推断） |
| `vcl admin`（9） | `project {create,list,archive}`、`member {add,list}`、`user disable`、`key {issue,list,revoke}` | `archive`、`disable`、`revoke` 支持 `--dry-run` 预演 |
| 产物与检索（10） | `ref resolve`、`requirement upsert`、`prd upsert`、`ui-spec {upsert,get}`、`ui-spec image upload`、`design upsert`、`task {upsert,context}`、`test-case upsert` | 正文与 JSON 均支持 `--file -` 从 `stdin` 读取 |
| 溯源、版本与构建（6） | `trace {link,unlink,chain}`、`revision diff`、`build {register,list}` | `trace unlink` 支持 `--dry-run` |
| QA 闭环（15） | `evidence {upload,get,download}`、`test-run {submit,list,get}`、`feedback {submit,list,get,route,triage,resolve,verify}`、`impact {list,ack}` | `evidence download` 使用 `"xb"` 独占写入拒绝覆盖本地文件 |
| 本地管理 `vcl-admin`（2） | `vcl-admin bootstrap --name ...`、`vcl-admin reset-key --name ...` | 直连 `DATABASE_URL`，支持 `--json` 输出明文 Key |

**`--json` 错误契约**：启用 `--json` 时，无论成功或失败均向 `stdout` 输出合法 JSON（失败体 `{"error": {"code", "message", "hint", ...}}`），非 `--json` 时错误输出至 `stderr` 并逐条展开 `candidates` 或 `unmet`。

**统一退出码表（核实自 `backend/vcl/adapters/cli/client.py` 与 `admin/main.py`）**：

| 退出码 | 语义 | 对应 `ErrorCode` |
| :---: | --- | --- |
| `0` | 执行成功 | — |
| `1` | 未知异常 / 数据库不可用（`vcl-admin`） | `DATABASE_UNAVAILABLE` 及未映射错误 |
| `2` | 参数/输入校验失败 | `VALIDATION_ERROR`、`EVIDENCE_REQUIRED`、`TARGET_KIND_MISMATCH` |
| `3` | 认证失败或服务端不可达 | `UNAUTHENTICATED`、`INVALID_KEY`、`KEY_REVOKED`、`KEY_EXPIRED`、凭据文件权限非 `0600` |
| `4` | 权限不足或账号停用 | `FORBIDDEN`、`USER_DISABLED`、`CSRF_REJECTED` |
| `5` | 乐观锁版本冲突 | `VERSION_CONFLICT` |
| `6` | 资源不存在 | `NOT_FOUND` |
| `7` | 状态机/门禁/业务冲突拒绝 | `GATE_NOT_SATISFIED`、`INVALID_STATE`、`LAST_ADMIN_KEY`、`LAST_ADMIN`、`CONFLICT`、`PROJECT_ARCHIVED`、`PAYLOAD_TOO_LARGE`、`BOOTSTRAP_REFUSED` |
| `8` | `ref` 模糊歧义需改用编号 | `AMBIGUOUS_REF` |

### 5.5 Vue 3 Web 工作台前端架构

1. **轻量响应式状态与全局 401/吊销拦截（无 Pinia）**：
   - `frontend/src/state/session.ts` 使用 Vue 3 原生 `reactive` + `readonly` + `computed` 维护 `session.principal` 与 `session.notice`；`state/project.ts` 维护当前项目切换状态。
   - `frontend/src/api/client.ts` 基于 `openapi-fetch` 创建同源客户端（`credentials: "same-origin"`），注册 `sessionGuard` 中间件：拦截除 `/api/v1/auth/login` 外的一切 HTTP `401` 响应，解析 `KEY_REVOKED` / `KEY_EXPIRED` / `USER_DISABLED` 并触发 `watchSessionEnd`，清空会话状态并携具体中文原因提示跳转 `/login`。
2. **路由表（`frontend/src/router.ts`，15 条命名页面路由 + 2 条重定向）**：
   - 认证与工作台：`/login`（`LoginView.vue`）、`/inbox`（`InboxView.vue`）。
   - 6 类主链产物（共用 `ArtifactView.vue` + `views/artifacts/modules.ts` 配置驱动）：`/p/:project/{requirements,prds,ui-specs,designs,tasks,test-cases}`。
   - 4 个 QA 闭环页面：`/p/:project/builds`（`BuildView.vue`）、`/p/:project/test-runs`（`TestRunView.vue`）、`/p/:project/feedback`（`FeedbackView.vue`）、`/p/:project/impact`（`ImpactView.vue`）。
   - 3 个超管页面（`meta.role = "admin"`）：`/admin/projects`（`ProjectView.vue`）、`/admin/members`（`MemberView.vue`）、`/admin/keys`（`KeyView.vue`）。
   - 全局前置守卫 `router.beforeEach` 负责恢复 Cookie 会话、校验超管角色以及对无权限/拼错项目 key 自动回退。
3. **单一视觉令牌（`frontend/src/theme/tokens.ts`）**：
   - 集中定义 `color`（主色 `#2563eb`、画布 `#f7f8fa`、文本 `#1f2328`、语义色 success/warning/danger 及深色日志控制台 `#1f2328`）、`font`（系统无衬线 + 等宽字体）与 `size`（字号 `12–20px`、圆角 `6px`、间距 `4–32px`、导航宽 `208px`、顶栏 `52px`、抽屉 `560px/680px`）。
   - 同时导出 `antdTheme`（传给 Ant Design Vue `ConfigProvider`）与 `applyCssVariables()`（写入 `:root` CSS 变量），杜绝组件内硬编码色值。
4. **共享底座组件套件（26 个，位于 `frontend/src/components/`）与 URL 同步 `DetailDrawer`**：
   - 核心布局与数据组件：`AppShell`、`WorkPage`、`PageHeader`、`FilterBar`、`DataTable`、`DetailDrawer`、`DetailSection`、`FactList`、`FormField`、`EmptyState`、`ErrorNotice`、`StatusTag`。
   - 业务通用组件：`GlobalSearch`、`RefSelect`、`BuildSelect`、`MarkdownEditor`、`MarkdownViewer`、`TraceabilityBar`、`RevisionDiffModal`、`EvidencePicker`、`EvidenceList`、`LogPreview`、`FileButton`、`ImpactFlagList`、`AckImpactModal`、`GateNotice`。
   - **URL 同步抽屉（`composables/useDrawer.ts`）**：`openCode` 绑定 `route.query.ref`，`creating` 绑定 `route.query.new === "1"`，支持分享直链、浏览器前进/后退与刷新还原；配合 `useUnsavedGuard()` 在路由切换及 `beforeunload` 时提示放弃未保存草稿（会话已失效时自动放行）。
5. **`RouteForm.vue` 分流文案映射（`frontend/src/views/qa/routing.ts`，PR #5 校准基线）**：
   - `prd_design`：标题「**PRD / 设计缺陷 → 回流产品修订**」，副作用说明「目标改为待修订，下游的设计、任务和用例收到影响标记。」，目标选择器限定 `["prd_item", "ui_spec"]`（标签「需要修订的条目」）。
   - `code_impl`：标题「**代码实现缺陷 → 生成研发任务**」，副作用说明「为研发生成修复任务，不影响 PRD 与 UI 规范。」，目标选择器限定 `["system_design", "dev_task"]`（标签「受影响的设计或任务」）。

---

## 第 6 章 阿里云原生直启部署与质量门禁体系

### 6.1 原生直启架构（严禁 Docker）

生产环境运行于单台阿里云 ECS（Ubuntu 24.04）：

- **PostgreSQL 16+**：系统原生服务（`postgresql.service`），监听 `127.0.0.1:5432`。
- **VC Link API & MCP**：`uv` 构建的隔离虚拟环境 `/opt/vc-link/backend/.venv`，由 systemd 守护 `uvicorn vcl.adapters.api.app:app --host 127.0.0.1 --port 8000 --workers 1`。
- **Nginx**：对外监听 80/443，直接托管 `/opt/vc-link/frontend/dist` 静态资源，并将 `/api/`、`/health`、`/mcp` 反向代理至 `127.0.0.1:8000`。

### 6.2 `deploy/` 目录全量文件说明

| 文件名 | 职责与核心配置指令 |
| --- | --- |
| `deploy/vc-link-api.service` | systemd 单元：`After=network.target postgresql.service`，非特权用户 `vc-link:vc-link`，`WorkingDirectory=/opt/vc-link/backend`，`EnvironmentFile=/etc/vc-link/vc-link.env`，`StateDirectory=vc-link`（自动创建 `/var/lib/vc-link`），`ExecStart=...uvicorn vcl.adapters.api.app:app --host 127.0.0.1 --port 8000 --workers 1`，`Restart=on-failure`（`RestartSec=3`，`TimeoutStopSec=20`，`KillSignal=SIGTERM`） |
| `deploy/nginx-vc-link.conf` | 生产 Nginx 模板：`upstream vc_link_api`（`keepalive 16`）；`client_max_body_size 500m`（允许上传录屏等大证据）；`/api/`、`/health`、`/mcp` 均显式传递 `proxy_set_header Host $http_host;`（保留端口以匹配 CSRF `Origin`）与 `X-Forwarded-Proto $scheme`；`/mcp` 额外配置 `proxy_buffering off;` 与 `proxy_read_timeout 3600s;` 保障 MCP SSE/流式长连接；`/assets/` 配置 `try_files $uri =404` + `max-age=31536000, immutable`；`/` 配置 `no-cache` + SPA 回退 `try_files $uri $uri/ /index.html` |
| `deploy/vc-link.env.example` | 环境变量模板（复制到 `/etc/vc-link/vc-link.env`，`chmod 600`） |
| `deploy/init-local-pg.sh` | 幂等初始化本地 PostgreSQL：自动探测并启动 PG 集群，创建/更新 `vcl` 角色与数据库并授予 `public` schema 权限 |
| `deploy/lib.sh` | 公共脚本库：加载环境文件、判断 systemd/本地 PID 模式、管理进程 PID |
| `deploy/start.sh` | 统一启动脚本：已安装 systemd 单元时启动 `vc-link-api.service` 与 `nginx.service`；否则以本地 PID 模式启动 `uvicorn --workers 1` 与复用生产模板生成的本地 Nginx 实例，并轮询 `/health` 就绪 |
| `deploy/stop.sh` | 统一停止脚本：systemd 模式下仅停止 `vc-link-api.service`（避免误停同机其他 Nginx 站点）；本地模式下同时停止本地 Nginx 与 API 进程 |
| `deploy/status.sh` | 状态探针：输出运行态、PID、`/health` 与 Web 可达性；API 未运行时返回退出码 `1` |

### 6.3 环境变量清单与运维规程

**`/etc/vc-link/vc-link.env`（及可选运行变量）**：

| 变量名 | 默认值（`settings.py`） | 生产推荐值 / 说明 |
| --- | --- | --- |
| `DATABASE_URL` | `postgresql+psycopg://vcl:vcl@127.0.0.1:5432/vcl` | 生产必须替换为强密码连接串 |
| `VCL_API_HOST` | `127.0.0.1` | 仅监听本机回环，由 Nginx 对外代理 |
| `VCL_API_PORT` | `8000` | 与 Nginx `upstream` 及 systemd `ExecStart` 一致 |
| `VCL_DATA_DIR` | `data`（相对 `backend/`） | 生产配置为 `/var/lib/vc-link`，存放证据与示例图 |
| `VCL_SESSION_TTL_HOURS` | `12` | Web Cookie 会话有效期（小时） |

**冷启动、升级与备份规程**：

1. **首次冷启动**：安装 PostgreSQL 16+、Node.js 22、`uv`、Nginx → 拉取代码至 `/opt/vc-link` → 配置 `/etc/vc-link/vc-link.env` → `cd backend && uv sync --frozen --no-dev && uv run alembic upgrade head` → `uv run vcl-admin bootstrap --name "Admin"`（离线保存初始明文 Key）→ `cd ../frontend && npm ci && npm run build` → 安装 `vc-link-api.service` 与 `nginx-vc-link.conf` → `systemctl enable --now vc-link-api nginx`。
2. **版本升级**：`git pull` → `cd backend && uv sync && uv run alembic upgrade head` → `cd ../frontend && npm ci && npm run build` → `sudo systemctl restart vc-link-api` → `curl -sf http://127.0.0.1:8000/health`。
3. **备份与恢复**：**PostgreSQL（`pg_dump -Fc`）与 `VCL_DATA_DIR`（`rsync`/`tar`）必须成对备份与同步恢复**，否则 `evidences.path` 或 `ui_spec_images.path` 将指向缺失文件。

### 6.4 质量门禁体系（`make verify`、`make e2e` 与 CI）

1. **`make verify`（内循环唯一门禁，定义于 `Makefile`）**：
   - `db-up` → `./deploy/init-local-pg.sh` 确保真实 PostgreSQL 就绪。
   - `backend-verify`：`ruff check .` → `ruff format --check .` → `mypy`（`strict = true`）→ `alembic upgrade head` → `pytest -q`（27 个测试模块，覆盖架构守卫、RBAC、并发锁、审计、API/MCP/CLI）。
   - `schema-check`：导出 OpenAPI → 重新生成 `frontend/src/api/schema.d.ts` → `diff -u` 零漂移校验。
   - `frontend-verify`：`eslint . --max-warnings=0` → `vue-tsc --noEmit` → `vitest run` → `npm run build`。
2. **`make e2e`（真实栈浏览器冒烟门禁，`scripts/e2e.sh`）**：
   - 使用独立临时库 `vcl_e2e`、独立目录 `.run/e2e/data`、独立端口（默认 API `8100`、Nginx `8180`），执行迁移与 `vcl-admin bootstrap` 后启动真实 `uvicorn + Nginx`，运行 `frontend/e2e/` 下 4 条 Playwright 核心流程：
     1. `auth.spec.ts`：有效 Key 登录收件箱，无效 Key 被拒绝。
     2. `admin.spec.ts`：超管管理项目/成员/密钥，吊销 Key 后目标会话立即失效并跳转登录页。
     3. `traceability.spec.ts`：需求 → PRD → UI 规范 → 设计 → 任务 → 构建全链路追溯，以及 PRD 修订后的 Unified Diff 展示。
     4. `feedback-loop.spec.ts`：真实测试运行 → 提交缺陷反馈 → `prd_design` 分流 → 修订与下游 `ack_impact` → 落地门禁通过 → QA 复测验收闭环。
   - 测试结束后自动检查 `.run/e2e/vc-link-api.log` 中**不得出现任何 `Traceback` 或 `Internal Server Error`**。
3. **GitHub Actions（`.github/workflows/ci.yml`）**：在 `ubuntu-24.04` 原生安装 PostgreSQL 16 与 Nginx（无 Docker），对每次 `push` 到 `main` 与所有 `pull_request` 顺序执行 `make verify` 与 `make e2e`，失败时自动上传 `frontend/e2e-report/` 与 `.run/e2e/*.log`。

---

## 附录

### 附录 A：错误码、HTTP 状态码与 CLI 退出码对照表（22 个 `ErrorCode`）

核实自 `backend/vcl/domain/errors.py`、`adapters/api/errors.py` 与 `adapters/cli/client.py`：

| `ErrorCode` | HTTP 状态码 | `vcl` CLI 退出码 | 典型触发场景 |
| --- | :---: | :---: | --- |
| `UNAUTHENTICATED` | `401` | `3` | 缺失或无效 API Key / Web 会话过期 / 服务不可达 |
| `INVALID_KEY` | `401` | `3` | API Key 格式非法 |
| `KEY_REVOKED` | `401` | `3` | Key 已被吊销（含关联 Web 会话） |
| `KEY_EXPIRED` | `401` | `3` | Key 已过 `expires_at` |
| `USER_DISABLED` | `403` | `4` | 用户账号已被停用 |
| `FORBIDDEN` | `403` | `4` | RBAC 角色无权、非项目成员、非 `handler_role`/`owner_role` |
| `CSRF_REJECTED` | `403` | `4` | Cookie 鉴权写请求缺失或不匹配的 `Origin` |
| `NOT_FOUND` | `404` | `6` | 项目、实体、版本、构建或文件不存在 |
| `CONFLICT` | `409` | `7` | 项目 Key 重复、唯一键冲突 |
| `BOOTSTRAP_REFUSED` | `409` | `7` | 非空库重复执行 `vcl-admin bootstrap` |
| `VERSION_CONFLICT` | `409` | `5` | `expected_version` 与当前 `entity.version` 不一致 |
| `AMBIGUOUS_REF` | `409` | `8` | `ref` 命中多条候选或写操作仅模糊子串命中 |
| `LAST_ADMIN_KEY` | `409` | `7` | 试图吊销唯一活跃超管的最后一把活跃 Key |
| `LAST_ADMIN` | `409` | `7` | 试图停用或降级系统唯一活跃超管 |
| `INVALID_STATE` | `409` | `7` | 非法状态流转、直接置 `TestCase=passed`、重复 `ack_impact` |
| `PROJECT_ARCHIVED` | `409` | `7` | 向已归档项目发起写操作 |
| `GATE_NOT_SATISFIED` | `409` | `7` | `resolve_test_feedback` 下游落地门禁存在 `unmet` 项 |
| `PAYLOAD_TOO_LARGE` | `413` | `7` | MCP 内联上传图片或证据超过 `2 MB` |
| `VALIDATION_ERROR` | `422` | `2` | 必填字段缺失、枚举值非法、JSON 格式错误 |
| `EVIDENCE_REQUIRED` | `422` | `2` | 测试运行、失败/阻塞用例、反馈提交或复测验收缺少证据 |
| `TARGET_KIND_MISMATCH` | `422` | `2` | `prd_design` 指向设计/任务，或 `code_impl` 指向 PRD/UI 规范 |
| `DATABASE_UNAVAILABLE` | `503` | `1` | 数据库连接失败 |

### 附录 B：SRS v1.0 ↔ SDD v1.0 章节与需求映射表

| SRS v1.0 章节 / 需求编号 | SRS 主题 | SDD v1.0 对应设计章节 |
| --- | --- | --- |
| 第 2 章（系统总体概述） | 产品定位、无内置 LLM、单核三端边界 | 第 1 章（1.1–1.4 总体架构与模块边界） |
| 第 3 章 / `FR-01` ~ `FR-03` | 4 角色 RBAC、个人 API Key 治理、项目成员隔离 | 第 3 章（3.1–3.4 认证、权限矩阵与防锁死） |
| `FR-04` ~ `FR-07` | 原始需求、PRD、UI 规范与示例图管理 | 第 2 章（2.2.2、2.4、2.5）与第 5 章（5.1–5.5） |
| `FR-08` ~ `FR-11` | 系统设计、开发任务、构建基线、TraceLink 与任务上下文 | 第 2 章（2.2.2）与第 4 章（4.2） |
| `FR-12` ~ `FR-18` | 证据上传、结构化 `TestRun`、双路径 `TestFeedback`、影响标记与落地门禁 | 第 2 章（2.2.3、2.5）与第 4 章（4.3–4.4） |
| `FR-19` ~ `FR-20` | 四角色 `my_inbox` 与全局检索 | 第 4 章（4.5）与第 5 章（5.1、5.5） |
| `FR-21` ~ `FR-22` | `ref` 双模式解析与歧义消解 | 第 4 章（4.1） |
| 第 6 章（多端接入规格） | Web / REST API / MCP / CLI 规格 | 第 5 章（5.1–5.5） |
| 第 7 章（核心数据实体与状态机） | 实体字段、约束与状态机契约 | 第 2 章（2.1–2.3）与第 4 章（4.4） |
| `NFR-01` ~ `NFR-04` | 密钥哈希、CSRF、防锁死、Append-only 审计 | 第 3 章（3.1–3.5） |
| `NFR-05` ~ `NFR-07` | 并发编号、乐观锁、幂等键与单归属证据 | 第 2 章（2.4–2.5）与第 4 章（4.3） |
| `NFR-08` ~ `NFR-09` | 分层隔离、OpenAPI 零漂移与 `make verify`/`make e2e` | 第 1 章（1.3）、第 5 章（5.3）与第 6 章（6.4） |
| `NFR-10` ~ `NFR-13` | 阿里云原生直启部署（无 Docker、`--workers 1`、systemd、Nginx、备份） | 第 1 章（1.2）与第 6 章（6.1–6.3） |
