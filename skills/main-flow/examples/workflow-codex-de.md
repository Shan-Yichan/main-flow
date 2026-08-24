# 示例 A：Codex D / E 并行

> 非规范性 `vendor-adapters` profile 示例；产品能力、实例名与业务目录不是 core 默认值，使用前必须按当前运行时验证。

## 拓扑

```text
Main (Cursor 或 Codex Main 会话)
├── Codex D → WP-03 (API)
└── Codex E → WP-08 (报表)
```

## Main 步骤

1. 创建 `.main-flow/execution-state.yaml`
2. 为 D、E 各生成任务包：
   - `D`: `task_id: TASK-WP03-API`, `executor_id: D`
   - `E`: `task_id: TASK-WP08-REPORT`, `executor_id: E`
3. 各任务包指定独立 `worktree` / `branch`
4. 通过 FileHandoffAdapter 将任务包路径写入 `.main-flow/task-packages/`

## Executor D 完成

1. D 在授权范围内完成 API 实现
2. 运行测试，生成 commit `abc1234`
3. 写入 `.main-flow/notifications/...-TASK_COMPLETED-TASK-WP03-API.yaml`
4. 生成 completion-summary.md
5. `delivery_status: PENDING`（Codex 跨会话无原生 inbox）

## Main 收到后

1. 加载通知，核对 commit 与验收
2. `decision: ACCEPTED`，更新 D 的任务状态
3. 检查 WP-08 是否依赖 WP-03；若 E 为 BLOCKED，解除阻塞并通知 E

## 审计要点

- 两个 Executor 分支独立
- 通知文件各含 `notification_id`
- Main 未确认前 E 的通知仍为 PENDING 或 DELIVERED（Main 加载后更新）
