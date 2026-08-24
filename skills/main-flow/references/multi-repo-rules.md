# 多仓库与嵌套仓库

本文件只适用于已选择 `git-isolation` profile 的任务；无 Git profile 的多 workspace 协作只记录 workspace identity、Ownership 与依赖。

## 支持范围

- 单仓库
- 多仓库（每个仓库独立分支 / Worktree / Commit）
- 嵌套 Git 仓库
- 主仓库 + 业务仓库组合

## 任务包结构

多仓库时使用 `repositories[]` 替代单一 `repository` / `worktree` / `branch`：

```yaml
repositories:
  - repository: /path/to/main-repo
    worktree: /path/to/main-repo.worktrees/wp-03
    branch: feat/wp-03-api
    base_branch: main  # example only; resolve from the target repository
    allowed_scope:
      allowlist: ["src/api/"]
      denylist: ["docs/contract/"]
  - repository: /path/to/frontend-repo
    worktree: /path/to/frontend.worktrees/wp-03
    branch: feat/wp-03-ui
    base_branch: main  # example only; resolve from the target repository
    allowed_scope:
      allowlist: ["packages/login/"]
```

## 规则

- **不得**因一个任务涉及多仓库，就默认共用同一分支或同一 Commit
- 每个仓库独立记录 `commit`（完成报告中按仓库列出）
- Executor 仅在任务包列出的仓库内写入；其他仓库只读

## 未列入任务包的嵌套仓库

- 只读
- 不创建分支
- 不创建 Worktree
- 不提交
- 不修改

## 嵌套仓库发现

若执行中发现未声明的嵌套 `.git`：

1. 停止写入
2. 发送 `BOUNDARY_TRIGGERED`
3. 请 Main 更新任务包 `repositories[]` 或明确只读策略

## 与 Git Isolation Profile 的关系

多仓库显式选择场景可组合宿主批准的 `git-isolation` profile；Main 须在 Execution State 中记录每个仓库的选择结果，Worker 不得自行扩大仓库列表。
