# Profiles

## Core 与 Profile 边界

Main-flow core 只定义协作 Contract：角色、风险与授权记录、Task Package、Ownership、并行条件、状态转换、Terminal Callback、Main Review 和 truthful notification 状态。Core 不假设特定 Agent 产品、Git 托管平台、组织 policy、网络服务或本机工具。

Profile 是宿主显式选择的能力组合。任务包必须在 `runtime_capability` 中记录所需能力、实际可用能力、选中的 route、允许的 fallback 与状态。未安装、未探测或未经宿主 policy 允许的 profile 不得被假定存在。

## 标准 Profiles

| Profile | 提供的能力 | 选择条件 | 缺失时行为 |
|---|---|---|---|
| `governance-strict` | 将宿主风险、授权与审计 policy 映射到 G0–G3 | 宿主有更严格的全局或项目 policy | 采用 core 边界或更严格宿主边界 |
| `git-isolation` | Branch、Worktree、diff、Local Commit | 任务需要 Git，且项目允许本地变更 | 非 Git 任务保持 `not_applicable`；任务确实需要时报告 `CAPABILITY_GAP` |
| `controlled-local-ff` | manifest-bound 本地 fast-forward | 宿主有 fail-closed `check` / `accept` adapter | 不执行集成；禁止 direct merge fallback |
| `file-handoff` | `.main-flow/notifications/` 持久化通知 | Workspace 可写且任务授权状态持久化 | 生成内存摘要并标记未投递 |
| `vendor-adapters` | 宿主原生 session/subagent 通知 | 当前运行时探测到已验证 adapter | 降级为已选择的 file/manual route，绝不伪称送达 |
| `model-routing` | Model 与 reasoning effort 选择 | 宿主公开当前可用能力 | 使用宿主默认值并记录原因 |

## Profile Contract

每个 adapter 至少声明：

- capability id 与版本；
- 输入、输出和失败状态；
- 是否产生 filesystem、network、remote 或 production effect；
- fail-closed 条件与明确禁止的 fallback；
- 可验证的 delivery 或 completion evidence；
- 与宿主 policy 的优先级关系。

Profile 可以收紧 core，不能扩大用户授权，也不能改变 Main-only `ACCEPTED`、Worker Ownership 或共享 Contract 边界。

## Vendor 示例

`examples/workflow-codex-de.md`、`examples/workflow-cursor-agents.md` 与 `examples/workflow-mixed-agents.md` 是非规范性宿主示例，只用于展示 adapter 映射。产品名、实例 ID 与示例业务都不是 core 默认值；使用前必须按当前运行时重新验证。
