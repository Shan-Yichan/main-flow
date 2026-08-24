# 与现有 Skill 的组合

## Global G0–G3 Precedence

组合 Skill 不得覆盖全局 G0–G3 或新增批准门：G0 只加载不创建 state；G1 先 Capability Routing 到限制性 route 并连续执行/修复；G2 只暂停受影响动作；G3 拒绝。Authorization Reuse 继续有效，已授权 exact G2 action 不重复决策。任何组合均不得默认让用户 Terminal handoff，也不得因一个 Worker blocked 停止其他独立 Work Package。

`main-flow` **不重复实现**底层能力，而是统一定义角色、任务包、状态机、通知与 Main 回应。

## 组合矩阵

| 场景 | 调用 Skill | 关系 |
|------|------------|------|
| 创建隔离 Worktree | 宿主批准的 worktree capability | Main 或 Executor 按任务包调用 |
| 单会话内逐步执行计划 | 宿主 plan-execution capability | 非 Main 多会话模式；可并存于单 Executor |
| 同会话子 Agent 实现 | 平台原生 Subagent | 仍由 Main 冻结 Ownership 与并行边界 |
| 并行独立排查 | 宿主 parallel-agent capability | 仅当 Main 拆成独立域；仍受任务包约束 |
| 完成前验证 | 宿主 validation capability | Executor **必须**遵守 |
| 验收前审查 | 宿主 review capability | Main 应独立调用 |
| 阻塞调试 | 宿主 debugging capability | Executor 在授权范围内 |
| TDD | 宿主 test-first workflow | Executor 实现手段 |
| Local Commit | `git-isolation` profile / 项目工作流 | 仅选择 Git profile 时由 Worker 按 `commit_policy` 执行 |
| Push / PR / MR | 宿主 submission capability | G2 决策后由 Main 授权；Executor 不自行执行 |
| 分支收尾 | 宿主 branch-finalization capability | Main 在 INTEGRATED 前可选 |
| YAML 多角色编排 | 宿主 workflow runner | 不同抽象；runner 不自动承担跨会话状态 |
| 进度小结 | 宿主 progress-report capability | Main Dashboard 补充，不替代 main-flow |
| Runtime Capability | 平台原生 typed tool / 受控 wrapper | Main 记录 route；无安全能力时报 `CAPABILITY_GAP`，不静默回退 |
| Exact local FF | `manifest_bound_check_accept` | 仅 Main / Integrator；strict frozen identity，禁止 Worker、任意 route 与 fallback |

## 与同会话 Subagent 的区别

| 维度 | 同会话 Subagent | main-flow |
|------|----------------------------|-----------|
| 会话模型 | 通常同一会话 | 跨会话 / 跨 Agent |
| 状态持久化 | TodoWrite / 计划文件 | `.main-flow/execution-state.yaml` |
| 通知 | 子 Agent 返回给父 Agent | 结构化事件 + Adapter |
| 验收 | 两阶段 review | Main 显式 ACCEPTED |
| 分支/Worktree | 不强制 | 仅选择 `git-isolation` profile 时映射 |

## 与 executing-plans 的区别

- `executing-plans`：单 Executor 会话加载计划并执行。
- `main-flow`：Main 拆包、多 Executor、主动通知、风险路由与状态机。

单 Executor 且用户明确「Main 模式」时：Main 仍派发任务包，Executor 可用 `executing-plans` 执行包内子步骤。

## 与 workflow-runner 的区别

- `workflow-runner`：YAML 步骤 + 角色扮演，无 Executor 状态机。
- `main-flow`：面向长期并行开发与审计，不替代 agency YAML。

## 不应组合的情况

- 只有 1 个不可独立拆分的 Work Package → 不要强行启用并行 main-flow
- 已由 `git-isolation` profile 完成隔离 → main-flow 只引用映射，不重复分支规则

普通 validation failure 先使用宿主 debugging 与 validation capabilities 在 G1 内修复；只有失败证明 Capability Gap 或 G2/G3 边界时才停。已分配 Work Package 仍在 continuous scope 内时，组合能力连续运行，无需等待额外 handoff。

文件/目录私有化不需要额外 Skill：当任务包冻结 exact task-owned + allowlisted path 时，`600/700` 是 G1；ACL、ownership、共享路径或其他 mode 重新进入 G2 路由。
