# 示例 B：多个 Cursor Agent 并行

> 非规范性 `vendor-adapters` profile 示例；产品能力、实例名与业务目录不是 core 默认值，使用前必须按当前运行时验证。

## 拓扑

```text
Main (Cursor Chat — Main 角色)
├── Cursor Agent A → 前端任务 (WP-FE-01)
├── Cursor Agent B → 后端任务 (WP-BE-01)
└── Cursor Agent C → 测试任务 (WP-QA-01)
```

## 同父会话模式（CursorAgentAdapter）

Main 在同一 Cursor Chat 中通过 Task 工具派发：

```text
Task(A): 你是 Executor CURSOR-A。读取 .main-flow/task-packages/TASK-FE-01.yaml，按 main-flow Executor 流程执行。
Task(B): 你是 Executor CURSOR-B。读取 .main-flow/task-packages/TASK-BE-01.yaml ...
Task(C): 你是 Executor CURSOR-C。读取 .main-flow/task-packages/TASK-QA-01.yaml ...
```

**约束：**

- 各 Agent 的 `allowlist` 不重叠（A: `src/frontend/`, B: `src/backend/`）
- C 的 `denylist` 包含 A/B 的 write 路径，仅允许 `tests/` 与只读

## 独立 Chat 模式（降级 FileHandoff）

若 A/B/C 是**不同 Cursor Chat**：

- Main 生成任务包文件
- 用户或 Automation 在各 Chat 启动 Executor 并指向任务包
- 完成通知**必须**写入 `.main-flow/notifications/`
- Main Chat 定期加载 Execution State + 新通知文件

## C 完成后 Main 处理

1. C 发送 `TASK_COMPLETED`，验证项含 E2E 测试
2. Main 核对 A/B 是否已 `ACCEPTED`
3. 若 A 仍为 `IN_PROGRESS`，C 的集成测试可能标记 `TASK_AT_RISK`
4. Main 决定：等待 A/B 或仅合并 C 的测试资产

## 与 dev-progress 的配合

Main 可在 Dashboard 更新前调用 `dev-progress` 生成人类可读快照，但不替代结构化 Execution State。
