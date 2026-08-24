# Distribution

## Artifact Layout

Source checkout 中的 maintainer-only builder 生成以下自包含目录：

```text
main-flow-<version>/
├── README.md
├── LICENSE
├── MANIFEST.sha256
├── verify_package.py
└── skills/
    └── main-flow/
        ├── SKILL.md
        ├── references/
        ├── templates/
        ├── examples/
        └── scripts/
```

顶层 `LICENSE` 使用 Apache License 2.0 全文，`verify_package.py` 是 stdlib-only、只读、fail-closed 的 artifact verifier。它验证包内文件与随包 manifest 的一致性，但 verifier 与 manifest 属于同一信任域；安装者必须先通过独立可信渠道取得 tag、digest、signature 或 provenance 并认证发布来源，再执行任何包内 verifier 或其他代码。安装 bundle 不包含 maintainer-only builder、package verifier、对应 packaging tests、distribution templates、bytecode cache 或 symlink。

## Build and Verify

从 source Skill 根目录执行下列 maintainer 命令。Builder 与 packaging templates 故意不进入安装 bundle；用户安装后的 Skill 不负责再次打包自身。

```bash
python3 scripts/verify_release.py
python3 scripts/build_release.py --version 1.0.0 --output <empty-parent>
python3 <artifact-root>/verify_package.py <artifact-root>
```

Builder 拒绝已存在的 output、非严格 Semantic Version、无效 source、非官方 Apache-2.0 license bytes、symlink 与无法复算的 manifest。构建完成前，Builder 会调用 trusted bundle verifier 与 artifact 自带 verifier；两者合并覆盖所有普通文件的 UTF-8/私人路径检查、manifest 路径、精确文件集合、每个 SHA-256、release metadata、README 版本、license bytes、symlink 与非常规文件。之后还应在隔离临时目录运行安装 bundle 的 verifier 与 unit tests。

## Install

将 artifact 中的 `skills/main-flow/` 目录复制到宿主支持的 Skill registry 中，并保持目录名 `main-flow`。安装位置由宿主决定；本项目不把个人目录或 discovery symlink 当作公共标准。安装后重新启动或刷新宿主 Skill discovery，再运行：

```bash
python3 <installed-main-flow>/scripts/verify_release.py <installed-main-flow>
```

不要覆盖未知或已修改的现有安装；先比较版本、manifest 与本地改动。

## Update

1. 下载或检出明确版本，并验证发布方提供的 provenance。
2. 在独立目录运行顶层 `verify_package.py`，再运行 bundle release verifier 与 tests。
3. 备份本地 profile/adapter 配置；不要把它们合并进 core bundle。
4. 以原子目录替换方式更新，经验证后再刷新 discovery。
5. 若 `spec_version` 变化，先按 release notes 迁移 Task Package。

## Remove

只移除精确安装的 `main-flow` bundle。`.main-flow/` 是项目运行状态，可能包含审计证据，不应随 Skill 自动删除；是否保留或清理必须由项目 owner 决定。

## Publishing Boundary

本地构建不授权创建远端仓库、Push、Tag、GitHub/GitLab Release、包注册表上传、网站发布或外部通知。这些动作必须由发布者在宿主 risk policy 下分别授权，并绑定 exact repository、version 与 artifact identity。
