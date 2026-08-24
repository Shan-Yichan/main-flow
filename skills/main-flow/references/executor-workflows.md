# Executor 工作流

## Global G0–G3 Precedence

Executor 服从全局 G0–G3 与任务包中的精确授权。G0 不创建 `.main-flow` 状态；G1 使用 `runtime_capability.selected_route` 的限制性权限连续执行，不把普通命令默认 handoff 给用户 Terminal。G2 只暂停受影响动作，G3 拒绝；本 Worker 阻塞不影响其他独立 Worker 继续。

## 启动流程（必须按序）

1. 确认 `executor_id`、`executor_session_id`
2. 确认 `main_session_id`、`task_id`、`work_package_id`
3. 确认 workspace root 与实际执行上下文
4. 若选择 `git-isolation` profile，确认 `repository`（多仓库时见 `repositories[]`）
5. 若选择 `git-isolation` profile，确认 `worktree`、`branch` 与任务包一致
6. 若选择 `git-isolation` profile，核对 `git status`；否则将全部 Git evidence 标记为 `not_applicable`
7. 核对 `allowlist` / `denylist`
8. 核对 `dependencies` 是否满足
9. 核对 `risk_level`、`authorization_basis`、`authorization`、`current_phase`、`decision_policy`
10. 核对 `ownership`、`shared_surfaces`、`external_effects` 与 `parallel_policy`
11. 核对 `runtime_capability`、`model_recommendation` 与 `continuous_execution_scope`
12. 输出**启动摘要**（模板 `templates/executor-startup-summary.md`）
13. 更新任务状态 → `IN_PROGRESS`
14. 开始执行

### 环境不一致时

若 workspace 不一致，或已选择 `git-isolation` profile 时目录、分支、Worktree 与任务包不一致：

- **不得**直接开改
- 判断：安全切换 / 需建 Worktree / 任务映射错误 / 需通知 Main
- 必要时发送 `TASK_BLOCKED` 或 `BOUNDARY_TRIGGERED`

## 执行规则

- 在 Allowlist 内自主实现；不必为每个小步骤请示 Main
- 使用宿主 validation capability 完成任务包要求的检查；无证据不得宣称通过
- 普通 validation failure 先在 G1 范围内诊断、修复并重跑验证；仅当失败升级为 Capability Gap 或受保护边界时才暂停受影响动作
- 选择 `git-isolation` profile 时按 `commit_policy` 形成原子提交；否则 `commit_policy.enabled: false` 且 Git evidence 为 `not_applicable`
- 命中 `stop_conditions` 任一 → 暂停并通知 Main
- 仅暂停受影响动作；仍在授权范围内且无依赖的 G0 / G1 动作可继续
- Capability Routing 只能使用任务包允许的 route/fallback；无安全路线时报告 `CAPABILITY_GAP` / `BLOCKED_RUNTIME_CAPABILITY`，不得静默降级
- 仅可对任务包 `restrictive_permission_changes` 中 task-owned + allowlisted exact path 设置 `600/700`；不得修改 ACL/ownership、扩大权限或进行其他权限/安全配置与全局环境变化
- 不得自行删除重要资产、向外部发送内容、Push、Merge、Deploy 或操作生产环境

## 主动通知时机

| 事件 | 必须通知 |
|------|----------|
| 授权任务全部完成且验收满足 | `TASK_COMPLETED` |
| 无法继续 | `TASK_BLOCKED` |
| 业务或偏好取舍 / 重要资产删除 / Contract / Schema / Architecture / 权限安全 / 全局环境 / Scope / 外部发送 / 其他副作用 / 跨 WP 冲突 | `BOUNDARY_TRIGGERED` |
| 有风险但未阻塞 | `TASK_AT_RISK` |
| 当前完成且下一任务需 Main 确认 | `READY_FOR_NEXT_TASK` |

**禁止：** 静默完成后直接结束会话；默认要求用户手工复制结果给 Main；默认要求用户在 Terminal 代跑可由 Executor 完成的 G0/G1。

## 完成流程

1. 运行 `required_validation` 中的命令并记录输出
2. 逐项填写 `acceptance_criteria_results`
3. 确认 `boundary_status`（Contract/ADR/其他 WP 未越界）
4. 生成结构化通知 YAML（`templates/notification-task-completed.yaml`）
5. 生成人类摘要（`templates/completion-summary.md`）
6. 通过 Adapter 发送；记录 `notification_id` 与 `delivery_status`
7. 任务状态 → `COMPLETED`，然后 → `AWAITING_MAIN`
8. 等待 Main Response；收到 `CHANGES_REQUESTED` 则修复后再次通知

## 连续执行

当 `continuous_execution_scope.enabled: true` 且未命中 `pause_on`：

- 可连续执行 listed tasks
- 默认包含当前 assigned Work Package；授权与精确绑定未失效时不等待新的用户确认、Terminal handoff 或 `READY_FOR_NEXT_TASK`
- 每完成一个子 task 仍须验证；只有选择 `git-isolation` profile 时才要求 Commit
- 仅在 scope 内最后一个 task 或需 pause 时发送 `TASK_COMPLETED` / `READY_FOR_NEXT_TASK`
- 若不确定是否在 scope 内 → `READY_FOR_NEXT_TASK`

## G2 处理

Worker 不直接向用户拆分提问。命中 G2 时：

1. 停止受影响动作并保留现场。
2. 将证据、已完成验证、推荐方案与备选方案通知 Main。
3. Main 使用 `templates/g2-decision-package.yaml` 合并为 1 个用户决策包。
4. 收到 Main 的明确重新授权后才继续受影响动作。

G1 exact local FF 使用 `authorization.status: inherited_goal`、`decision_policy: fast_lane` 与 `authorized_exact_action` frozen identity block；G2 已明确授权的 exact action 使用 `explicitly_authorized` + `authorized_exact_action` decision policy。两者都只有 Main / Integrator 可按非空 `revalidate_on` 校验 frozen identity 并走 `manifest_bound_check_accept`；Worker 收到 exact merge 包必须拒绝启动并通知 Main。绑定漂移则 `authorization.status → invalidated` 并停止该动作。
