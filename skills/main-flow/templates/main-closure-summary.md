# Main Closure Summary

## 本阶段结果

- 状态：`<result_status>`
- 结果：<一句话结果>
- 验证：<聚合后的关键验证证据>

## Next-step Routing

- Continuation Status：`<continuation_status>`
- 下一阶段：`<next_phase>`
- 下一动作：`<next_action>`
- 风险等级：`<next_risk_level>`
- G0 Preparation：`<g0_preparation_status>`
- 连续执行证据：`<continuation_evidence>`

`<continuation_status>` 必须是：

- `AUTO_STARTED`：下一阶段 G0/G1 已在同一回合启动
- `G2_DECISION_REQUIRED`：G0 准备已完成，等待一个真实用户决策
- `WORKFLOW_COMPLETE`：原目标已无后续阶段
- `CAPABILITY_GAP`：缺少执行能力，但不是用户授权问题

不得只写“下一阶段未启动”后结束。

## 用户决策卡（仅 G2）

仅当 `G2_DECISION_REQUIRED` 时输出 3–6 行（每项为单行 scalar）；每行最多 120 字符、总计最多 400 字符：

> 下一步：<动作>（G2）  
> 推荐：<方案与一条关键理由>  
> 批准后仅执行：<精确动作>；不执行：<重要排除项>  
> 请回复：批准或拒绝

Machine-readable Contract payload、JSON identity block、raw SHA/digest、字段赋值清单、路径、checksum、完整验证、Model / Effort 和备选取舍保存在 Main-owned 决策记录中，不复制到用户卡片。发生影响决策的漂移时只用自然语言概括变化，raw value 仍留在内部。

发送前运行 `scripts/validate_main_response.py --render-user-request <main-response.yaml>`，逐行原样使用输出，不得重写或追加内部 payload。
