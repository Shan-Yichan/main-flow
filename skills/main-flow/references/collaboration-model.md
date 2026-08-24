# 协作模型

## Global G0–G3 Precedence

全局 G0–G3、用户授权与安全边界优先于角色分工：G0 只观察且不创建状态，G1 用限制性权限与 Capability Routing 连续交付，G2 只暂停受影响动作，G3 拒绝。Authorization Reuse 适用于绑定未漂移的 exact action；不得以协作为由重复请示或默认把工作 handoff 给用户 Terminal。一个 Worker blocked 时，其他无依赖 Worker 继续。

## 角色定义

### Main（总控会话）

Main 是当前项目或工作流的总控会话，负责「做什么、谁来做、做到哪里、边界是什么、何时算完成、完成后进入什么阶段」。

**职责：**

- 理解项目目标与总体状态
- 拆分 Work Package、Task 与执行顺序
- 判断 G0–G3，记录授权依据与当前阶段
- 仅在至少 2 个独立 Work Package 无共享文件 / Contract 时并行
- 创建或识别 Executor，派发结构化任务包
- 定义 Allowlist、Denylist、验收标准、Stop Conditions
- 维护任务、Executor、依赖映射；仅在选择 `git-isolation` profile 时维护分支与 Worktree 映射
- 接收 Executor 主动通知并做出决定
- 处理跨任务依赖与冲突
- 维护 Dashboard、Contract、Decision、Execution State
- 选择与风险、复杂度相称的 Model / Effort
- 冻结 authorization 与 runtime_capability；处理 `CAPABILITY_GAP`，并为 G1 exact local fast-forward 选择 controlled typed route
- Main / Integrator 独占 exact local FF；满足受控条件时自动 G1，不得把 Merge task package 分配给 Worker
- Review、验收、业务或偏好取舍、重要资产删除、权限或全局环境变化、外部发送、不满足受控 G1 条件的 Merge、Push、Deploy 与生产动作决策

**可运行环境：** 任何能够读取项目上下文、执行 Main-owned Review 并维护任务状态的 Agent runtime。

### Executor（执行会话）

Executor 是接受 Main 授权、负责具体任务执行的会话。`D`、`E`、`CURSOR-A` 等只是实例 ID，不是固定角色类型。

**职责：**

- 读取并核对 Main 下发的任务包
- 在授权范围内自主实现、测试；仅在选择 `git-isolation` profile 时按任务包提交
- 更新自己的执行状态
- 完成、阻塞、越界、风险时**主动通知 Main**
- Main 未重新授权前，不进入未授权阶段
- 发现业务或偏好取舍、重要资产删除、共享 Contract、Schema、Architecture、权限、安全、全局环境、范围、外部发送或其他副作用变化时，停止受影响动作并通知 Main

**可运行环境：** 任何能够验证任务包并在冻结 Ownership 内执行的独立 Agent session。

## 决策边界

```text
Main 决定：
- 做什么
- 谁来做
- 做到哪里
- 哪些边界不能突破
- 什么条件算完成
- 完成后进入什么阶段

Executor 决定：
- 在授权范围内如何实现
- 如何测试
- 选择 `git-isolation` profile 时如何形成提交
- 如何整理证据和报告
```

## Executor 可自主

- 阅读代码、制定实施步骤
- 编写代码、修改文档、增加测试
- 运行验证、修复自己引入的问题
- 选择 `git-isolation` profile 时形成原子提交
- 在 G0 / G1 范围内连续执行，无需逐步确认
- 普通验证失败先在 G1 范围内修复；已有 Work Package 的连续范围有效时不等待用户 handoff

## Executor 不可自主

- 扩大任务范围或进入未授权 Phase / Gate
- 修改项目级 Contract 或 Architecture Decision
- 合并其他 Executor 分支或修改其 Worktree
- 把未验证状态报告为完成
- 无证据假设依赖已完成
- 因「看起来合理」整理、移动或删除其他资产
- 修改共享 Contract、Schema、Architecture、权限、安全配置或全局环境
- 删除重要资产或向外部发送内容
- Push、Merge、Deploy 或执行生产操作

G1 允许 Worker 对 Ownership/Allowlist 同时覆盖的 exact task-owned path 做限制性 `600/700` 初始化；这不授权 ACL、ownership、共享路径或权限扩大。

## 与 Git 分支的关系

- Main 是**协作角色**，不是 Git 的 `main` 分支。
- 任务包中的 `base_branch` / `branch` 仅在选择 `git-isolation` profile 时使用；它们是 Git 概念，与 Main 角色分离。
- 选择 `git-isolation` profile 时，多 Executor 可各自持有不同分支与 Worktree，由 Main 维护映射；未选择时使用 workspace 与 Ownership 映射。
