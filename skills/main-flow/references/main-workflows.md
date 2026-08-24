# Main 工作流

## Global G0–G3 Precedence

Main 先应用全局 G0–G3 和 Authorization Reuse，再应用本工作流。G0 只加载已有 Execution State，不创建状态；G1 用限制性 runtime route 连续执行。不得默认让用户在 Terminal 代跑 Agent 可完成的 G0/G1。G2/G3 只影响命中边界的动作；一个 Worker `BLOCKED` 时继续调度其他独立 Work Package。

Main 收到 Executor 通知后，按事件类型执行。处理完毕应通过 Adapter 或 FileHandoff 向 Executor 返回 **Main Response**（模板见 `templates/main-response.yaml`）。

## 通用前置步骤

1. 加载已有 `.main-flow/execution-state.yaml`；G0 下不存在时保持无状态并直接报告
2. 定位 `task_id`、`executor_id` 与 workspace；仅在选择 `git-isolation` profile 时定位仓库、分支、Worktree
3. 读取通知 payload 与 summary
4. 将通知状态更新为 `ACKNOWLEDGED`（处理开始时）或处理完成后更新

## TASK_COMPLETED

1. 定位 Task 与 Executor；若选择 `git-isolation` profile，再定位分支、Worktree、Commit 与 Git 状态
2. 核对完成报告与 `acceptance_criteria_results`
3. 核对验证证据（测试 / lint / build 输出或明确缺失原因）
4. 核对 Contract、Architecture、Allowlist / Denylist
5. 判断是否需要额外 Review → 调用宿主批准的 review capability
6. 更新 Execution State 中任务状态
7. 检查依赖任务是否因此解除 `BLOCKED`
8. 决定 Main 动作（择一或多选）：
   - `ACCEPTED`
   - `CHANGES_REQUESTED`
   - `REJECTED`
   - `READY_TO_INTEGRATE`
   - `NEXT_TASK_AUTHORIZED`（附带下一任务包或 continuous scope 确认）
9. 生成 Main Response 并通知 Executor

## TASK_BLOCKED

1. 判断阻塞是否真实（非 Executor 误判）
2. 判断是否可由 Main 直接解决（补输入、澄清验收标准）
3. 检查是否依赖其他 Executor 未完成
4. 可选：调整任务包、重新分配 Executor、升级优先级
5. 向 Executor 返回**明确可执行**的新指令或等待条件
6. 若 `blocker_type: capability`，先做 Capability Routing；无安全 route 时保留 `CAPABILITY_GAP` / `BLOCKED_RUNTIME_CAPABILITY`，同时继续其他独立 G0/G1 Work Package

## BOUNDARY_TRIGGERED

1. 要求 Executor **暂停**当前扩展动作（在 Response 中明确）
2. 评估是否需要 Contract Change 或 Architecture Decision
3. 评估是否需要扩大 Allowlist 或切换 Phase
4. 做出决策后重新授权（新任务包或修订字段）
5. 未决策前不得让 Executor 继续越界工作

## TASK_AT_RISK

1. 记录风险，不默认失败
2. 决定：继续观察、追加验证、缩小范围、或转为 `CHANGES_REQUESTED`
3. 必要时同步给其他 Executor（若 cross_work_package_dependency）

## READY_FOR_NEXT_TASK

1. 核对 `continuous_execution_scope` 是否仍有效
2. 核对下一任务依赖与输入是否就绪
3. 若仍是同一已分配 Work Package 且授权未失效：直接连续执行，不等待新 handoff 或 `authorization_refresh`
4. 若未就绪：说明等待条件，任务回到 `ASSIGNED` 或 `READY`

## Completion 后的 Next-step Routing

阶段、Integration Gate 或 Work Package 完成不是默认终点。Main 必须在同一回合先完成下一阶段的 G0 readiness、依赖和风险判断，再选择且实际落实一个状态：

- `AUTO_STARTED`：下一阶段为 G0/G1，已经开始执行并记录 fresh `continuation_evidence`。
- `G2_DECISION_REQUIRED`：G0 准备完成，只暂停真正 G2 动作；用户可见请求限制为 3–6 个单行 scalar、每行最多 120 字符且总计最多 400 字符。Machine Contract/JSON、raw SHA/digest 与字段赋值清单留在内部完整十项决策包。
- G2 卡片必须由 `validate_main_response.py --render-user-request` 从已验证的 `main-response.yaml` 生成，并逐行原样发送；不得在最终回复中重新拼接或附加内部记录。
- `WORKFLOW_COMPLETE`：原目标不存在剩余逻辑阶段。
- `CAPABILITY_GAP`：缺少受控 route；不要求用户代跑 Terminal，也不伪装成 G2 授权问题。

Main 填写 `templates/main-response.yaml` 的 `next_step_routing`，运行 `scripts/validate_main_response.py`，再按 `templates/main-closure-summary.md` 汇报。禁止只写“下一阶段未启动”、只列建议或把可以自动执行的 G0/G1 留给用户再次下令。

## Main 派发任务包

1. 从 Execution State 分配 `executor_id`（用户或 Main 指定实例 ID）
2. 判断风险、授权依据、当前阶段与决策策略
3. 写入 `authorization` 并按 `revalidate_on` 复用仍精确有效的授权；完成 `runtime_capability` 路由。G1 权限初始化只允许 task-owned + allowlisted exact path 的 `600/700`
4. 冻结 Ownership 与共享 Surface；只有至少 2 个独立 Work Package 且无共享文件 / Contract 时才启用并行
5. 填写 `templates/task-package.yaml` 全部必填字段与 Model / Effort 推荐
6. 运行 `scripts/validate_task_package.py`（必须）
7. 仅当任务需要并已选择 `git-isolation` profile 时，调用宿主批准的 capability 创建/更新 Worktree 与分支
8. 通过 Adapter 派发，任务状态 → `ASSIGNED`
9. Executor 启动后 → `IN_PROGRESS`

## G2 Human Decision Required

命中业务或偏好取舍、重要资产删除、权限或安全配置、全局环境、Schema、Contract、外部发送、Push、不满足受控 G1 条件的 Merge、Deploy 或生产操作等 G2 边界时，Main 不把同一决策拆成多个问题。Main 汇总所有 Worker 证据，使用 `templates/g2-decision-package.yaml` 一次提交风险等级、原因、推荐与备选方案、Model / Effort、进度、验证和下一步。等待期间不阻塞无关的 G0 / G1 Work Package。

若 `authorization.status: explicitly_authorized` 已精确覆盖该 G2 action，Main 改用 `authorized_exact_action`，按 `revalidate_on` 重新校验后执行受控路线，不重复提交决策包。决策包必须填写 `parallel_work_still_running`，说明未受影响的并行工作是否仍在运行。真正需要用户决定时，完整记录保留十项字段，但面向用户仅发送 3–6 行决策卡。

Exact local FF 属于原目标时按 `G1 + fast_lane + inherited_goal` 自动执行，不要求首次额外用户批准。它必须由 Main / Integrator 持有任务，`executor_id == ownership.owner` 且 changed paths 精确匹配 Ownership/Allowlist；冻结 repository/branch/base-source-reviewed SHA，拒绝 empty `revalidate_on`、Worker executor、任意 route/fallback、fetch/pull/push/remote/non-FF 及 production/deploy effects。

## Dashboard 维护

Main 应使 Execution State 能回答：

- 当前有哪些 Executor、各在哪个 workspace；选择 Git profile 时再记录分支 / Worktree
- 各 Task 状态与最后通知时间
- 哪些 Task 被阻塞、被哪条依赖卡住
- 哪些 Task 待验收、待集成
- 各 Task 风险等级、当前阶段、授权依据与 Model / Effort
