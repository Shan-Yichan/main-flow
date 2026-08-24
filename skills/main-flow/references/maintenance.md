# Maintenance

## Support Scope

1.0 系列维护以下公共 surface：`SKILL.md`、`templates/`、`scripts/validate_task_package.py`、`scripts/validate_main_response.py`、`scripts/verify_release.py`、fixtures 与 references 中明确标记的 Contract。Vendor examples 与可选 adapter 行为是非规范性材料，支持范围由对应 profile 声明。

## Versioning

- Distribution 使用 Semantic Versioning。
- 文档澄清、兼容修复与新增非破坏性 profile 使用 patch/minor release。
- Task Package、状态机、风险语义或 validator 接受集合的破坏性变化必须提升 distribution major 与 `spec_version`。
- 缺失 `spec_version` 的 legacy v1 支持至少持续到 2.0；移除前必须先在一个 minor release 中弃用并提供迁移说明。

## Change Procedure

1. 记录目标、风险、授权与变更 surface。
2. 为行为变化先增加失败测试，再实现最小修复。
3. 运行全部 unit tests、policy Harness、release verifier 与 clean-environment package test。
4. 由非作者 Review exact diff、兼容性、安全边界与发布证据。
5. 行为变更与 registry scope/directory move 分开提交；每次生命周期晋级只移动一级。
6. 发布说明列出 breaking changes、迁移步骤、已验证平台与已知限制。

## Dependencies

正式脚本保持 Python standard-library only。新增运行时 dependency 需要安全、许可证、可移植性与维护成本 Review；不得仅为便利引入依赖。

## Deprecation

弃用项必须记录：首次警告版本、替代方案、最早移除版本与迁移验证。至少保留一个 minor release 的警告窗口；安全紧急修复可缩短窗口，但必须在发布说明中解释。

## Release Evidence

每个正式 release 至少保存：source commit、版本、构建命令、manifest digest 集合、完整测试结果、clean-environment 结果、独立 reviewer 结论、已知限制与授权边界。退出码本身不是业务成功证据；应核对当前运行的测试数量与 artifact 内容。
