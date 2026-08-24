# 状态模型

## Global G0–G3 Precedence

状态机不得改变全局 G0–G3：G0 只加载已有 state，不因观察请求创建 `.main-flow/`；G1 使用限制性 runtime route 连续执行与修复；G2 只暂停受影响动作；G3 不进入执行状态。授权按 `authorization.revalidate_on` 复用，Capability Routing 记录为 `READY` / `CAPABILITY_ROUTING` / `CAPABILITY_GAP` / `BLOCKED_RUNTIME_CAPABILITY`。一个 Worker 阻塞不改变其他独立 Worker 的可运行状态，也不得默认生成用户 Terminal handoff。

## 任务状态

| 状态 | 设置者 | 含义 |
|------|--------|------|
| `PLANNED` | Main | 已规划，尚未就绪 |
| `READY` | Main | 依赖已满足，可分配 |
| `ASSIGNED` | Main | 已派发给 Executor，尚未启动 |
| `IN_PROGRESS` | Executor | 已启动并在执行 |
| `AT_RISK` | Executor / Main | 尚未阻塞但存在风险 |
| `BLOCKED` | Executor | 无法继续，等待 Main |
| `AWAITING_MAIN` | Executor | 已通知 Main，等待决定 |
| `CHANGES_REQUESTED` | Main | Main 要求修改 |
| `COMPLETED` | Executor | 授权范围内工作完成（待 Main 验收） |
| `ACCEPTED` | Main | Main 验收通过 |
| `READY_TO_INTEGRATE` | Main | 可进入集成 |
| `INTEGRATED` | Main | 已集成到目标分支或发布线 |
| `CLOSED` | Main | 任务关闭 |
| `CANCELLED` | Main | 任务取消 |

## 关键流转规则

- **`COMPLETED` 仅由 Executor 设置**；表示「我认为授权范围内已完成」，不是最终验收。
- **`ACCEPTED` 仅由 Main 设置**；Executor 不得自行 `COMPLETED → ACCEPTED`。
- Executor 通知 Main 后，通常进入 `AWAITING_MAIN`；Main 回应后转为 `ACCEPTED` / `CHANGES_REQUESTED` / 其他。
- `BLOCKED` 与 `AT_RISK` 可并存记录：阻塞为主状态，风险写入通知字段。
- 普通 `validation_failure` 不直接产生用户等待状态；先进入 G1 repair loop。只有升级为 Capability Gap 或受保护边界时才进入 `BLOCKED` / `AWAITING_MAIN`。
- 当前 assigned Work Package 的 `continuous_execution_scope` 默认有效；授权/输入/依赖未失效时连续执行，不经过额外 `READY_FOR_NEXT_TASK` 往返。
- G1 restrictive permission state 必须记录 exact task-owned paths 与 `600/700`；authorized exact local FF state 必须记录 frozen identity、controlled route 和 Main/Integrator role，任一漂移 fail closed。

## Next-step Routing 状态

每次阶段、Integration Gate 或 Work Package 完成时，Main 必须更新 `next_step_routing`；缺失该记录不得发布 Closure Summary。

| 状态 | 含义 |
|------|------|
| `AUTO_STARTED` | 下一阶段 G0/G1 已实际启动 |
| `G2_DECISION_REQUIRED` | G0 准备完成，等待一个真实用户决策 |
| `WORKFLOW_COMPLETE` | 原目标没有剩余逻辑阶段 |
| `CAPABILITY_GAP` | 缺少安全 runtime route，且未把问题转嫁为用户授权 |

`G2_DECISION_REQUIRED` 必须绑定 Main-owned 完整决策记录和 3–6 个单行 scalar 用户决策卡。用户卡片每行最多 120 字符、总计最多 400 字符，且不得包含 machine Contract/JSON、raw SHA/digest 或字段赋值清单。其他状态不得携带用户批准请求。`AUTO_STARTED` 不能只记录计划；必须有下一动作已启动的事实证据。

## 通知状态

| 状态 | 含义 |
|------|------|
| `NOT_REQUIRED` | 当前动作无需通知 |
| `PENDING` | 已生成通知，待投递（含 `MAIN_NOTIFICATION_PENDING`） |
| `SENT` | 已调用 Adapter 发送，待确认送达 |
| `DELIVERED` | 已确认 Main 侧收到（含 ACK 或可读文件被 Main 加载） |
| `FAILED` | 发送失败且重试用尽（`MAIN_NOTIFICATION_FAILED`） |
| `ACKNOWLEDGED` | Main 已处理并回应 |

**铁律：** 未确认送达时，不得标记为 `DELIVERED`。

## 事件类型

| Event | 触发方 | Main 动作概要 |
|-------|--------|---------------|
| `TASK_COMPLETED` | Executor | 核对证据 → ACCEPT / CHANGES / REJECT / NEXT |
| `TASK_BLOCKED` | Executor | 判断阻塞 → 补输入 / 重分配 / 等待依赖 |
| `BOUNDARY_TRIGGERED` | Executor | 暂停扩展 → Contract / ADR / 授权决策 |
| `TASK_AT_RISK` | Executor | 评估风险，不一定失败 |
| `READY_FOR_NEXT_TASK` | Executor | 确认连续执行授权与下一任务输入 |

## Execution State 位置

默认：`<workspace>/.main-flow/execution-state.yaml`

可选覆盖：Execution State 中 `state_root` 字段。

## 映射重确认条件

以下情况 Main / Executor 必须重新确认 workspace 与 Session 映射；仅在选择 `git-isolation` profile 时重新确认分支、Worktree 与仓库映射：

- 分支变更、Worktree 重建（仅 Git profile）
- Executor Session 切换
- 任务转移给其他 Executor
- 同一 Executor 并行多任务
- 仓库切换（仅 Git profile）
- Main 上下文恢复后无法确认旧映射
