# 通知 Adapter

## 设计原则

- 优先使用**当前环境真实存在**的跨会话能力。
- 不得假装已向 Main 发送消息。
- 写入本地文件 **≠** Main 已收到；须标记投递状态并说明外部投递方式。
- Adapter 与具体产品解耦；按运行时探测选择。

## Adapter 抽象

```text
MainNotificationAdapter
├── NativeSessionAdapter     # 宿主原生 session/subagent 回调（若可用）
├── FileHandoffAdapter       # 写入 .main-flow/notifications/（默认可用）
└── ManualFallbackAdapter    # 生成可复制摘要，标记 PENDING
```

## 选择顺序

1. **探测原生能力**（见下表）
2. 若存在且任务包 `notification_policy.require_delivery: true`，使用对应 Adapter
3. 发送失败：重试最多 **2** 次（间隔由 Agent 自行等待，不阻塞伪造成功）
4. 仍失败 → `MAIN_NOTIFICATION_FAILED`，保留通知文件
5. 无原生能力 → `FileHandoffAdapter` + `MAIN_NOTIFICATION_PENDING` + 明确告知用户/Automation 如何投递

## Capability 选择

| 能力 | 典型 Adapter | 说明 |
|------|----------------|------|
| 宿主原生回调 | NativeSessionAdapter | 必须由当前运行时探测并验证 delivery semantics |
| Workspace 文件写入 | FileHandoffAdapter | 只证明 artifact 已写入，不证明 Main 已收到 |
| 无自动能力 | ManualFallbackAdapter | 生成可复制摘要并保持 `PENDING` |

具体产品映射属于 `vendor-adapters` profile，见 `references/profiles.md` 与 `examples/`。示例中的能力可能随宿主版本变化，使用前必须重新探测。

## 通知记录字段

每次发送或降级写入时，必须记录：

```yaml
notification_id: "<uuid or monotonic id>"
main_session_id:
executor_id:
executor_session_id:
event_type:
sent_at: "<ISO8601>"
delivery_status: PENDING | SENT | DELIVERED | FAILED
adapter_used:
payload_path: ".main-flow/notifications/<file>.yaml"
retry_count:
error:
```

## FileHandoffAdapter（默认）

**路径：** `.main-flow/notifications/<timestamp>-<event_type>-<task_id>.yaml`

**行为：**

1. 写入完整结构化通知 YAML
2. 同时写入 `.main-flow/notifications/<notification_id>.summary.md` 供 Main 快速阅读
3. 更新 `execution-state.yaml` 中对应 Executor 的 `last_notification_at` 与 `last_notification_id`
4. 设置 `delivery_status: PENDING`
5. 输出明确说明：「已写入 handoff 文件；Main 会话需加载该文件或等待 Automation 转发」

**Main 确认收到后：** 由 Main 将状态更新为 `DELIVERED` 或 `ACKNOWLEDGED`（可在 main-response 中记录）。

## NativeSessionAdapter

适用：Main 与 Worker 位于宿主明确支持回调的 session/subagent 关系中。

**行为：**

1. Main 使用宿主原生能力派发 Worker，并传递经验证的任务包或其受控引用
2. Worker 完成时，在原生返回中包含结构化 Terminal Callback
3. Main 验证 sender、task identity 与 payload 后更新 Execution State
4. 若宿主不能确认回调关系或 delivery，必须降级 FileHandoffAdapter 或 ManualFallbackAdapter

## ManualFallbackAdapter

当用户环境无任何自动投递：

1. 生成 `templates/completion-summary.md` 格式的人类摘要
2. 标记 `MAIN_NOTIFICATION_PENDING`
3. 明确提示：「请将以下摘要粘贴到 Main 会话，或运行项目 Automation」
4. **不得**声称 Main 已收到

## 审计要求

- 所有自动通知与状态变更必须可追溯（notification_id + 文件路径 + 时间戳）
- Executor 完成会话前，必须确认通知步骤已执行（成功或已降级记录）
