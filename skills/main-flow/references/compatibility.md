# Compatibility

## Supported Runtime

- Skill loader：能够读取标准 `SKILL.md` frontmatter 与 bundle-relative references 的 Agent runtime。
- Release verifier 对 frontmatter 使用可移植的 strict flat subset：字段必须是无缩进的简单 ASCII key，值必须是非空的单行 plain/simple-quoted ASCII scalar；`name` 与 `description` 必须存在，且 `name` 值为 `main-flow`。tag、anchor、alias、merge、escape、flow/block collection、nested mapping 与其他复杂 YAML 表达均 fail closed。
- Python：CPython 3.10 或更高版本；验证脚本仅使用 Python standard library。
- Filesystem：UTF-8、普通文件与 workspace-relative paths。Symlink 不作为发布包中的可移植文件。
- Git：core 不要求 Git；未选择 profile 时 repository/worktree/branch/commit 字段为 `null` 或 `not_applicable`。只有 `git-isolation` 与 `controlled-local-ff` profiles 要求宿主提供对应能力。
- Network：core 验证与构建不需要网络。

当前发布在 macOS 上验证。Linux/POSIX 预期兼容，但应在目标环境复跑正式验证；Windows 尚未验证。宿主原生的 session、subagent、notification 与 model API 通过 profiles 接入，不属于 core 兼容性承诺。

## Task Package Contract

当前 `spec_version` 为 `1`。为兼容历史包，缺失 `spec_version` 按 legacy v1 读取；这包含 pre-1.0 exact-FF route identifier 的受限兼容 shim，仅对 unversioned package 生效，并计划在 2.0 移除。显式 v1 只能使用公共 `manifest_bound_check_accept` route；显式未知版本与任意重复 top-level field 必须 fail closed。未来破坏性 Contract 变化会提升 major spec version。

验证器接受 **Main-flow YAML subset**，不是任意 YAML：

- UTF-8 文本与 ASCII field names；
- 使用模板所示的空格缩进，不接受 tab；
- mapping、block scalar 与 block list 使用模板中的布局；
- policy boolean 仅接受未加引号的 `true` / `false`；
- 不依赖 anchor、alias、tag、merge key 或复杂 flow collection；
- Inline comment 仅用于模板示例，不应承载业务值。

调用方若要生成兼容包，应从 `templates/task-package.yaml` 开始并运行 `scripts/validate_task_package.py`。不要把通用 YAML parser 的“可解析”误认为 Main-flow Contract 已通过。

## Object IDs

当前 exact-action validator 接受 40 位小写十六进制 Git object ID，即 SHA-1 object format。使用 SHA-256 object format 的仓库应报告 `CAPABILITY_GAP`，不得截断、重写或绕过 adapter 验证；该扩展需要新的兼容性测试与版本化 Contract。

Exact-action 的 `repository_root` 必须是 lexical canonical absolute path；validator 拒绝 relative、`.`、`..`、重复分隔符与 trailing separator。执行 adapter 还必须以实际 filesystem identity 验证 realpath 且拒绝 symlink/identity drift，文本 validator 不把路径存在性当作执行证据。

## Compatibility Matrix

| Surface | 1.0 支持状态 |
|---|---|
| Core docs/templates | Supported |
| CPython 3.10+ validators | Supported |
| Legacy package without `spec_version` | Read-compatible as v1 |
| Unknown `spec_version` | Rejected |
| Git SHA-1 object format | Supported by exact-action validator |
| Git SHA-256 object format | Not yet supported |
| macOS | Verified |
| Linux/POSIX | Expected; target validation required |
| Windows | Unverified |
| Vendor-native adapters | Profile-specific; runtime validation required |
