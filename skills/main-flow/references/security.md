# Security

## Trust Boundary

Main-flow core processes local text files and produces local validation output. Core validators and the release verifier do not require network access, credentials, remote APIs, production access or elevated privileges. Optional profiles may add effects, but only after the task package and host policy explicitly authorize the exact route and scope.

## Protected Data

- 不得把 Secret、token、private key、credential、个人数据或生产数据写入 Task Package、Execution State、notification、fixture、log 或 release artifact。
- 不得读取、显示、传输、记录、hash-display 或提交真实 Secret。
- Repository path、branch、commit/object ID 与 changed paths 可能是敏感元数据；只在任务所需的本地记录中保留，并按项目 policy 处理。
- 用户可见 G2 卡片不得包含 machine-readable identity、raw SHA/digest 或内部 routing record。

## Filesystem Safety

- 所有写入必须位于冻结的 project/task-owned Allowlist；core 不授权修改宿主全局配置。
- 拒绝发布包中的 symlink、父目录逃逸与私有用户绝对路径。
- 未知、预先存在、共享或重要资产不属于自动 cleanup 范围。
- 权限、ownership、ACL 或 Secret 初始化由宿主 policy 决定；core 不提供绕过机制。

## External Effects

Push、remote mutation、Deploy、Release、production operation、real external send 与不满足受控条件的 Merge 都必须由宿主 risk router 授权。`controlled-local-ff` profile 仅允许 frozen identity、local-only、fast-forward-only 的 `manifest_bound_check_accept` route，且禁止任何 fallback。

## Notifications

`SENT`、`DELIVERED` 与 `ACKNOWLEDGED` 是不同状态。文件写入仅证明 handoff artifact 存在，不能证明 Main 已收到。Adapter 返回不明确、失败或超时时必须 fail closed 并保留 truthful 状态。

## Reporting Vulnerabilities

公开分发时，应通过发布仓库的 private security reporting channel 报告漏洞；不要在公开 issue 中粘贴 Secret、真实 repository identity 或可利用的生产细节。若分发仓库尚未配置该 channel，维护者应先建立安全联系方式，再开放外部贡献。
