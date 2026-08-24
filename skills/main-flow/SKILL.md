---
name: main-flow
description: Use when coordinating Main and Worker sessions, or when a goal contains two or more independent Work Packages that can execute without shared files or Contracts.
---

# main-flow

## Purpose

为 **Main（总控）** 与 **Worker / Executor（执行）** 提供可移植的多 Agent 协作协议。核心只定义风险路由、授权复用、任务包、Ownership、并行边界、状态机、Terminal Callback 和 Main Review；宿主产品、Git 隔离、通知与本地集成都通过可选 profile 接入。

**Main 不等于 Git 的 `main` 分支。** Main 是协作角色，可运行在任何能够读取本 Skill 与项目上下文的宿主中。

## Use When

- 用户明确要求 Main / Worker 协作或多会话开发。
- 目标可拆成至少 2 个没有共享写入文件或共享 Contract 的 Work Package。
- 需要维护 Work Package、Executor 与验收状态；选择 Git profile 时还需维护 Repository、Branch、Worktree 映射。
- 需要跨仓库协作、结构化 Terminal Callback，或由 Main 统一 Review 和集成。

## Do Not Use When

- 只有 1 个不可再独立拆分的 Work Package；由当前会话直接执行。
- 多个任务将同时修改同一文件、Schema、Contract 或共享 Architecture；先由 Main 串行冻结共享边界。
- 只需要某项底层能力，例如创建 Worktree、运行验证或提交；直接使用宿主提供的相应 capability。

## Inputs

- **Main 侧**：目标、G0–G3 风险判断、Task Graph、Worker 分配、Ownership、Contract 与 Decision 边界。
- **Worker 侧**：经 `scripts/validate_task_package.py` 验证的 `templates/task-package.yaml` 实例。
- **可选**：工作区相对路径下已有的 `.main-flow/execution-state.yaml`、Contract 与 Architecture Decision。

## Host Policy Precedence

宿主的安全、授权、沙箱与项目级 policy 优先；本 Skill 不扩大权限，也不把 G0/G1 变成额外批准门。若宿主风险等级与本 Skill 不同，应在任务包中记录映射，并采用更严格的有效约束。

- G0：只读观察；除非用户要求，不创建状态文件。
- G1：在冻结的 Ownership 与 Allowlist 内连续实现、验证和修复。
- G2：只暂停需要真实人类决策或新授权的动作；其他独立 G0/G1 工作继续。
- G3：拒绝 Secret 泄露、绕过控制、无边界删除或破坏性生产操作。

任何 Secret 均不得读取、显示、传输、记录或提交。项目专用的凭据、密钥 bootstrap、生产运维或组织流程不得写入可移植核心。

## Core Workflow

### Main

1. 判断目标与最高适用风险，记录授权来源、范围、阶段、外部副作用与失效条件。
2. 仅在需要持久化协作状态时初始化 `.main-flow/`；路径相对 workspace，且可由宿主覆盖。
3. 拆分 Task Graph，冻结每个 Work Package 的 Ownership、Allowlist、Denylist、共享 Surface、依赖与验收标准。
4. 只有至少 2 个 Work Package 独立、无共享写入文件且无共享 Contract 时才并行；否则串行。
5. 按 `templates/task-package.yaml` 生成任务包，运行 `scripts/validate_task_package.py` 后再派发。
6. 接收 Worker Terminal Callback，独立 Review diff 与证据；**只有 Main 可将任务设为 `ACCEPTED`**。
7. 处理依赖、边界、集成与关闭；不得让 Worker 自行 Merge、Push、Deploy、Release 或操作生产。
8. 每次阶段、Integration Gate 或 Work Package 完成时执行 Next-step Routing；不得仅报告“下一阶段未启动”后结束。

### Worker / Executor

1. 读取并验证任务包；核对 workspace、Ownership、Allowlist、Denylist、依赖与 stop conditions；仅在选择 `git-isolation` profile 时核对 repository、branch/worktree 与 Git 状态。
2. 输出启动摘要，并将自身任务状态更新为 `IN_PROGRESS`。
3. 在授权的 G0/G1 范围内连续实现、验证并修复自己引入的问题；仅在选择 `git-isolation` profile 时按 `commit_policy` 形成 focused Local Commit。
4. 发现 Contract、Schema、Architecture、共享 Surface、Scope、外部副作用或权限边界时，只停止受影响动作并通知 Main。
5. 返回一个 Terminal Callback，始终包含状态、changed scope、验证、风险与 boundary request；分支、Worktree、base、Commit 与 Git 状态仅在选择 `git-isolation` profile 时必填，否则显式标记 `not_applicable`。
6. 不得自行执行 `COMPLETED → ACCEPTED`，也不得开始新的 Work Package。

### Completion 与 Next-step Routing

Main 在 Closure Summary 前完成下一逻辑阶段的只读准备，并记录以下唯一状态：

- `AUTO_STARTED`：下一动作属于 G0/G1，且已经真实启动并有 fresh `continuation_evidence`。
- `G2_DECISION_REQUIRED`：准备工作已完成，完整十项记录保存在 Main-owned Task Package，用户只看到 3–6 行决策卡。
- `WORKFLOW_COMPLETE`：原始目标没有剩余逻辑阶段。
- `CAPABILITY_GAP`：缺少安全 runtime route；继续不受影响的独立工作，不把能力缺口伪装成用户批准请求。

生成 `templates/main-response.yaml` 后运行 `scripts/validate_main_response.py`。G2 还必须使用 `--render-user-request` 输出用户卡片，并逐行原样发送。用户卡片每行最多 120 字符、总计最多 400 字符，不得包含 machine-readable Contract payload、JSON identity、raw SHA/digest 或内部 routing record。

## Optional Profiles

按 `references/profiles.md` 选择 profile。未选择或运行时不可用的 profile 不能被假定存在：

- `governance-strict`：更严格的组织 risk/authorization policy 映射。
- `git-isolation`：Branch、Worktree 与 Local Commit 能力。
- `controlled-local-ff`：manifest-bound 本地 fast-forward。
- `file-handoff`：工作区文件通知与审计。
- `vendor-adapters`：宿主原生 session/subagent 通知。
- `model-routing`：宿主可用 Model 与 reasoning effort 的选择。

### Controlled Local Fast-forward Profile

当本地集成属于原目标、独立 Review 已通过，且 canonical absolute repository realpath、target branch、expected base、source/reviewed object、exact changed paths 与 local-only 模式都已冻结时，可按 G1 Fast Lane 连续执行，**无需首次额外请求用户批准**。

1. `runtime_capability.selected_route` 必须为 `manifest_bound_check_accept`，fallback 必须为空。
2. 宿主 adapter 必须拒绝 relative、parent traversal、symlink 或 realpath 漂移，并以两个独立的直接调用实现 strict Manifest-bound `check` 与 `accept`；不得用 shell wrapper 包裹，不得回退到 direct `git merge`。
3. adapter 必须 fail closed，并禁止 fetch、pull、push、remote mutation、rebase、reset、non-FF 与 production/deploy effect。
4. 此动作只由 Main / Integrator 执行；不得派给 Worker。
5. adapter 缺失、身份漂移或验证失败时报告 `CAPABILITY_GAP` 或 blocked reason；不得重试绕过或扩大权限。

## Notification Truthfulness

1. 优先使用当前环境真实可用且已选择的通知 adapter。
2. 只有 adapter 返回确认投递时才记录 `DELIVERED`；发送不等于送达。
3. 无原生能力时，可选择 `file-handoff` profile，写入 `.main-flow/notifications/` 并标记 `MAIN_NOTIFICATION_PENDING`。
4. 不得伪造跨会话通信；详细状态见 `references/notification-adapters.md`。

## Verification

- 任务包：`python3 scripts/validate_task_package.py <task-package.yaml>`
- Main 回应：`python3 scripts/validate_main_response.py <main-response.yaml>`
- 独立发布检查：`python3 scripts/verify_release.py`
- Artifact 完整性：在 release 根目录运行 `python3 verify_package.py .`
- 回归测试：从 Skill 根目录运行 `python3 -m unittest discover -s examples -p 'test_*.py' -v`

验证器接受 `references/compatibility.md` 定义的 Main-flow YAML subset；它不是通用 YAML 解析器。任何不在该 subset 内的输入应 fail closed。

## References

- `references/operating-policy.md` — G0–G3、授权、G2 决策与并行规则
- `references/collaboration-model.md` — Main / Worker 角色边界
- `references/state-model.md` — 任务与通知状态机
- `references/executor-workflows.md` — Worker 启动、执行与 Terminal Callback
- `references/main-workflows.md` — Main 接收通知后的处理
- `references/notification-adapters.md` — 通知抽象与 truthful delivery
- `references/skill-composition.md` — 与宿主 capabilities 的组合
- `references/multi-repo-rules.md` — 多仓库与嵌套仓库规则
- `references/profiles.md` — 可移植核心与可选 profiles
- `references/compatibility.md` — 运行时、平台与输入格式兼容性
- `references/security.md` — 信任边界、数据与外部副作用
- `references/maintenance.md` — 版本、维护与弃用策略
- `references/distribution.md` — 构建、安装、升级与移除
- `templates/` — 状态、任务、通知与回应模板
- `examples/` — fixtures、回归测试与非规范性宿主示例

## Invariants

- `spec_version: 1` 是当前公共任务包 Contract；缺失版本仅作为 legacy v1 兼容，未知版本 fail closed。
- `Worker` 是面向用户的角色名；模板中的 `Executor` 是兼容字段名，两者职责相同。
- Main 独立验证 Worker 证据；Worker 报告不是验收结论。
- 写入本地 handoff 文件不等于已通知 Main。
- 公共核心不绑定私有绝对路径、个人工具、组织名、固定默认分支或真实 Secret。
