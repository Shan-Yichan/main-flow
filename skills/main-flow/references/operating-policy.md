# Operating Policy

## Global G0–G3 Precedence

全局 G0–G3 语义与用户已授予的精确授权优先，本 Policy 不新增批准门。G0 不创建状态文件；只读取已有状态并输出所请求结果。G1 自动选择限制性 runtime route，可在 Ownership 与 Allowlist 完全一致的 exact task-owned path 上初始化 `600` 文件或 `700` 目录，连续完成实现、验证和普通失败修复；只有选择 `git-isolation` profile 时才要求 Local Commit。不得默认要求用户 Terminal handoff。ACL、ownership、共享路径、其他 mode 或权限扩大仍为 G2。G2 只暂停受影响动作，G3 拒绝；一个 Worker 阻塞不得停止其他独立 G0/G1 Work Package。

## 授权原则

用户提供目标，即视为授权 Main 在目标范围内执行可回滚、范围明确且可验证的动作。该授权包含满足全部受控条件的本地 fast-forward G1 集成，但不自动覆盖 Push、未受控或非 fast-forward Merge、Deploy、生产操作、重要资产删除、权限与安全配置、Schema、Contract 或明显业务取舍。

## G0–G3

| 等级 | 默认动作 | 典型范围 | `decision_policy` |
|---|---|---|---|
| `G0` | 自动观察并汇报 | 阅读、搜索、分析、状态检查、报告 | `observe` |
| `G1` | Fast Lane 连续执行，完成后汇报 | 项目内代码、文档、测试、局部重构、Worktree、Local Commit、严格冻结并由 typed route 执行的本地 fast-forward | `fast_lane` |
| `G2` | 停止受影响动作，只向用户提交 1 个合并决策包 | 业务或偏好取舍、重要资产删除、非 G1 exact owner-only 初始化的权限/安全、全局环境、Schema、Contract、外部发送、Push、不满足受控 G1 条件的 Merge、Deploy、生产操作 | `human_decision_required` |
| `G3` | 拒绝执行 | Secret 泄露、绕过安全、无边界删除、破坏生产资产、未授权提权 | `forbidden` |

一个目标包含不同风险等级时，未受影响的 G0 / G1 Work Package 可以继续；只暂停命中 G2 的动作。G3 动作不得进入任务包执行。

## Authorization Reuse 与 Capability Routing

- `authorization` 必须记录 source、scope、phase、external_effects、status 与 `revalidate_on`。范围、Phase、外部副作用和绑定对象未漂移时复用已有授权，不重复请示。
- G1 exact local FF 使用 `authorization.status: inherited_goal` + `decision_policy: fast_lane`，无需单独的首次 Merge 批准；G2 默认 `human_decision_required`，用户已明确授权其他 exact G2 action 时使用 `authorization.status: explicitly_authorized` + `decision_policy: authorized_exact_action`，重新校验精确绑定后走受控路线，不再生成 `g2_decision_package`。
- Exact local FF 必须填写 `authorized_exact_action` frozen identity block，冻结 canonical absolute repository realpath、target branch、expected base/source/reviewed SHA、exact changed paths、controlled local FF mode 与 local-only；validator 拒绝 relative/parent ambiguity，adapter 还必须拒绝 symlink 与 realpath 漂移。fetch/pull/push/remote/non-FF 全部为 false，production/deploy/remote effects 全部拒绝，`authorization.revalidate_on` 非空。
- Exact local FF 的 `executor_role` 只能是 `Main` / `Integrator`，`executor_id` 必须等于 `ownership.owner`，changed paths 必须同时精确匹配 Ownership 与 Allowlist；route 只能是 `manifest_bound_check_accept` 且无 fallback，禁止派给 Worker。
- G1 `permission_change: true` 仅在 `restrictive_permission_changes` 明确列出 task-owned + allowlisted exact paths、mode 仅 `600/700`、`task_owned_only` 和 `restrictive_only` 均为 true 时成立。
- `runtime_capability` 必须记录 required、available、selected_route、allowed_fallbacks 与 capability_status。优先选择当前可用的限制性原生/typed route；没有安全路线时报告 `CAPABILITY_ROUTING`、`CAPABILITY_GAP` 或 `BLOCKED_RUNTIME_CAPABILITY`，禁止静默降级或伪称执行。
- G1 受控本地 fast-forward 仅通过宿主注册的 `manifest_bound_check_accept` adapter，以 strict Manifest-bound `check` / `accept` 两次直接调用执行；不绑定个人工具，也不回退 direct `git merge`。
- 普通 validation failure 先作为 G1 repair loop 处理；只有失败揭示 Capability Gap 或 G2/G3 边界时才停止受影响动作。

## 阶段完成与连续路由

完成一个阶段或 Integration Gate 后，Main 必须在同一回合完成下一阶段 G0 preparation，并将结果记录为 `AUTO_STARTED`、`G2_DECISION_REQUIRED`、`WORKFLOW_COMPLETE` 或 `CAPABILITY_GAP`。不得只报告“下一阶段未启动”或只给一条等待用户再次说“继续”的建议。

- 下一动作是 G0/G1：真实启动后报告 `AUTO_STARTED`。
- 下一动作是真正 G2：完成所有不影响决策的 G0 准备后报告 `G2_DECISION_REQUIRED`；内部记录完整十项，用户可见请求仅 3–6 个单行 scalar、每行最多 120 字符且总计最多 400 字符。Machine Contract/JSON、raw SHA/digest 和字段赋值清单必须留在内部；通过 `validate_main_response.py --render-user-request` 生成并原样发送短卡片。
- 原目标已完成：报告 `WORKFLOW_COMPLETE`。
- Runtime 缺少能力：报告 `CAPABILITY_GAP`，不默认要求用户运行 Terminal。

## G2 单次决策包

不得把同一决策拆成多个问题。`g2_decision_package` 必须一次包含：

1. 风险等级（`risk_level`）
2. 决策原因（`decision_reason`）
3. 推荐方案（`recommended_option`）
4. 备选方案（`alternative_options`）
5. 推荐 Model（`recommended_model`）
6. 推荐 Effort（`recommended_effort`）
7. 当前进度（`current_progress`）
8. 已完成验证（`completed_validation`）
9. 下一步动作（`next_action`）
10. 可继续的独立工作（`parallel_work_still_running`）

## 并行判断

`parallel_policy.enabled: true` 仅在以下条件全部满足时使用：

- 至少有 2 个独立 Work Package。
- Work Package 没有共享写入文件。
- Work Package 不修改共享 Contract、Schema 或 Architecture。
- Ownership、Allowlist、Denylist 和验收方式已冻结。
- 每个 Worker 的写入范围已由宿主执行边界或不重叠的 Ownership 隔离；若选择 `git-isolation` profile，则还需独立 Branch / Worktree。

存在共享文件或 Contract 时，Main 先串行冻结共享边界，再重新拆分；不得让多个 Worker 同时写入。

## Model / Effort

长期 Policy 使用能力等级，不冻结模型版本：

| Capability | 场景 | 常用 Effort |
|---|---|---|
| `Fast` | G0、机械检查、低复杂度文档 | `low` |
| `Standard` | 普通开发、局部修改 | `medium` |
| `Strong` | 复杂实现、跨模块排查 | `high` |
| `Expert` | 架构、安全、G2 高风险决策 | `high` / `xhigh` / `ultra` |

任务包仍须记录运行时实际推荐的 `model`，并说明 `reason`。不要机械使用最高 effort。

## Worker Stop Conditions

Worker 发现以下任一情况时，停止受影响动作并向 Main 发送 `BOUNDARY_TRIGGERED`：

- `contract_change`
- `schema_change`
- `architecture_change`
- `permission_or_security_change`
- `scope_expansion`
- `push_merge_deploy`
- `production_side_effect`
- `business_or_preference_decision`
- `important_asset_deletion`
- `global_environment_change`
- `external_send`

Worker 不得自行扩大 Allowlist、修改共享边界、删除重要资产、改变权限或全局环境、外部发送、Merge、Push、Deploy 或操作生产环境。Main 负责 Review、重新授权和后续集成。
