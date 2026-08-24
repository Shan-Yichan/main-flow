# Executor 完成摘要（供 Main 阅读）

Executor **`<executor_id>`** 已完成 **`<task_id>`**。

**Git Profile**：`<selected | not_applicable>`

**分支**：`<branch | not_applicable>`

**Commit**：`<commit | not_applicable>`

## 完成内容

- …

## 验证

- Tests: …
- Lint: …
- Build: …

## 边界确认

- 未修改 Contract
- 未修改 Schema
- 未修改 Architecture Decision
- 未修改权限或安全配置
- 未修改全局环境
- 未删除重要资产
- 未向外部发送内容
- 未自行决定业务取舍或个人偏好
- 未扩大 Scope
- 未执行 Push / Merge / Deploy 或生产操作
- 未修改其他 Work Package
- 未进入未授权阶段

## 风险或遗留项

- …

## 建议 Main

- [ ] 通过验收并关闭任务
- [ ] 启动下一任务
- [ ] 安排修复
- [ ] 处理跨任务依赖

## Next-step Signal

- 下一逻辑阶段：`<next_phase>`
- 建议风险等级：`<next_risk_level>`
- 可立即继续的 G0/G1：`<runnable_g0_g1>`
- 可能的 G2 边界：`<possible_g2_boundary>`

Executor 只提供信号；Main 必须完成 Next-step Routing，不能只报告“下一阶段未启动”。

---
**通知 ID**：`<notification_id>`  
**投递状态**：`<delivery_status>`  
**结构化报告**：`<payload_path>`
