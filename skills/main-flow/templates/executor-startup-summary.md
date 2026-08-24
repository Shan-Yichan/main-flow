# Executor 启动摘要

**Executor**：`<executor_id>`（role `<executor_role>`，`<agent_type>`，session `<executor_session_id>`）  
**任务**：`<task_id>` — `<title>`  
**Main**：`<main_session_id>`

## 环境核对

| 项 | 任务包 | 实际 | 结果 |
|----|--------|------|------|
| Workspace | | | OK / MISMATCH |
| Git Profile | selected / not_applicable | | OK / MISMATCH |
| 仓库 | | | OK / MISMATCH / NOT_APPLICABLE |
| Worktree | | | OK / MISMATCH / NOT_APPLICABLE |
| 分支 | | | OK / MISMATCH / NOT_APPLICABLE |
| Git 状态 | clean / not_applicable | | OK / DIRTY / NOT_APPLICABLE |

## 授权边界

- **风险 / 策略**：`<risk_level>` / `<decision_policy>`
- **授权依据**：`<authorization_basis>`
- **授权复用**：`<authorization.status>`；重验条件：`<authorization.revalidate_on>`
- **当前阶段**：`<current_phase>`
- **Ownership**：…
- **Shared Surfaces**：…
- **External Effects**：push / merge / deploy / production / external_send / important_asset_deletion / permission_change / global_environment_change 均为 false
- **Allowlist**：…
- **Denylist**：…
- **连续执行**：enabled / disabled
- **并行策略**：enabled / disabled；Work Package：…
- **Runtime Capability**：`<capability_status>`；route：`<selected_route>`；fallbacks：…
- **限制性权限变更**：无 / exact task-owned paths + modes `600/700`
- **Exact Action**：无 / frozen identity；执行角色必须为 Main / Integrator

## Model / Effort

- **Capability**：`<capability>`
- **Model**：`<model>`
- **Reasoning Effort**：`<reasoning_effort>`
- **原因**：`<reason>`

## 依赖

- `<task_id>` → `<status>`（满足 / 未满足）

## 结论

- [ ] 启动执行，状态 → `IN_PROGRESS`
- [ ] 环境不一致，通知 Main：`<事件类型>`
- [ ] 命中 G2 / Stop Condition，停止受影响动作并通知 Main
