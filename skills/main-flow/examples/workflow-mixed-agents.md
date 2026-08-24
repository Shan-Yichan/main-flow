# 示例 C：混合 Agent（Codex + Cursor + Claude Code）

> 非规范性 `vendor-adapters` profile 示例；产品能力、实例名与业务目录不是 core 默认值，使用前必须按当前运行时验证。

## 拓扑

```text
Main (Cursor)
├── Codex D → Contract Review (只读 + 评审报告)
├── Cursor Agent A → Implementation
└── Claude Code B → Validation / 测试基础设施
```

## 阶段划分

| 阶段 | Executor | 任务 | 状态流转 |
|------|----------|------|----------|
| 1 | Codex D | 评审 Contract，输出 findings | COMPLETED → Main ACCEPTED |
| 2 | Cursor A | 按 Contract 实现 | 依赖阶段 1 ACCEPTED |
| 3 | Claude B | 跑全量验证 + 兼容性检查 | 依赖阶段 2 COMPLETED |

## Codex D 任务包要点

```yaml
executor_id: D
objective: 评审 docs/contract.md 与 TASK 范围一致性，输出 findings
allowlist:
  - docs/contract.md
  - .main-flow/
denylist:
  - src/
commit_policy:
  require_commit: false
  no_commit_reason_allowed: true
```

D 完成 → `TASK_COMPLETED`，`commit: null`，`no_commit_reason: review-only`

## Cursor A 边界触发示例

A 实现中发现 Contract 不足 → `BOUNDARY_TRIGGERED`

Main 流程：

1. 暂停 A
2. 决定是否更新 Contract
3. 若更新，先派 D 或 Main 自己修订 Contract
4. 重新授权 A（revised task package）

## Claude B 阻塞示例

B 发现测试基础设施不可用 → `TASK_BLOCKED`

Main：

1. 确认环境 issue
2. 派 Cursor A 或用户修复 infra
3. B 保持 `BLOCKED` 直到 Main 返回 `BLOCKER_ACKNOWLEDGED` + 新指令

## 通知降级统一

三种 Agent 均无 guaranteed 跨会话 inbox → 默认 **FileHandoffAdapter**

- 所有通知落盘 `.main-flow/notifications/`
- Main 会话启动时加载 `execution-state.yaml` + 未 ACK 通知
- Automation（可选）监控目录并向 Main Chat 推送摘要

## 完整时间线（简）

```text
T0  Main 初始化 Execution State
T1  D ASSIGNED → IN_PROGRESS → COMPLETED → Main ACCEPTED
T2  A ASSIGNED → IN_PROGRESS → BOUNDARY_TRIGGERED → Main REAUTHORIZED
T3  A COMPLETED → Main ACCEPTED
T4  B ASSIGNED → BLOCKED → Main 修复 infra → B IN_PROGRESS → COMPLETED
T5  Main READY_TO_INTEGRATE → 可选宿主 submission / branch-finalization capability
```
