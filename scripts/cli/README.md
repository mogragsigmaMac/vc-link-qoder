# vcl 独立客户端构建

从项目根目录执行。打包机需要 CPython 3.14、uv 和原生平台工具。用户不需要安装 Python。
只复制 `backend/vcl/adapters/cli` 中的客户端模块，单独锁定依赖，不复制后端环境、数据库驱动或 `vcl-admin`。
`vcl admin` 是服务端鉴权的 HTTP 管理命令，与直连数据库的 `vcl-admin` 不同。

## 本机打包

```sh
python -I scripts/cli/build.py --output .run/cli-build
```

- macOS 构建当前架构的单文件 `vcl`，需要 Xcode Command Line Tools 的 `codesign`。
  本地 ad hoc 签名通过不等于 Apple Developer ID 签名或公证。
- Windows x64 使用系统 `curl` 获取 [CPython 官方嵌入包](https://www.python.org/downloads/release/python-31411/)。
  脚本核对固定 SHA-256，打包 `vcl.cmd`、私有运行时及目标平台 wheels。不要单独移动启动文件。
- 两种原生构建都解压成品，在临时用户目录检查 `vcl --help` 和无凭据的 `vcl auth whoami --json`。
  通过后才输出 ZIP 和同名 JSON。脚本拒绝覆盖已有文件。重试时换空目录。
- 缓存已准备好时设置 `UV_OFFLINE=true`，Windows 另传 `--embed` 指向已下载的官方嵌入包。
  维护依赖时在本目录更新 `pyproject.toml` 并执行 `uv lock`；与后端的 HTTP 客户端依赖保持一致。

## Windows 候选

```sh
python -I scripts/cli/build.py --windows-candidate --output .run/windows-candidate
```

非 Windows 机器可提前准备候选包，不能证明目标系统可运行。不要把候选放入下载目录。
[手动构建流程](../../.github/workflows/cli-release.yml)在各自原生系统执行构建与测试，仅上传工作流产物，不自动上线。

## 上架

核对来源、系统架构、签名要求和 SHA-256，在干净的目标系统按 [安装说明](install.txt)验证 CLI 与实际 Agent。
把通过验收的 ZIP 和配对 JSON 放入 `frontend/public/downloads/cli/` 后重新构建前端。
发布到用户机器前需由可信方提供独立的校验依据，不能仅依赖同一站点提供的摘要。
