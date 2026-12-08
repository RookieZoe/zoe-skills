# 脚本、运行环境与凭证

skill 需要代码时读取本文件。代码全部放在 `scripts/` 下，入口、核心实现、辅助模块都在这一个目录里。

## 目录结构

```text
<skill-name>/
├── SKILL.md
└── scripts/
    ├── setup-env.sh          # 创建隔离环境并安装依赖
    ├── pyproject.toml        # Python：包定义和 entry point
    ├── uv.lock               # Python：锁定依赖
    └── <module>.py           # Python：扁平模块
```

脚本有需要安装的依赖时，提供 `scripts/setup-env.sh` 管理隔离环境，`SKILL.md` 在第一次调用脚本的步骤里写明先运行它。只用标准库、零依赖的脚本不需要它，在 `SKILL.md` 里写明要求的运行时（例如 `node`、`python3`）即可。

## Python

- 用 flat layout：CLI 工具不需要 `__init__.py` 和嵌套包，单文件模块直接放在 `scripts/` 下。
- `pyproject.toml` 的 entry point 直接指向模块：`<cmd> = "<module>:main"`，例如 `upload:main`。
- 用 hatchling 构建时显式声明 `[tool.hatch.build.targets.wheel] only-include = ["<module>.py"]`。
- `setup-env.sh` 在 skill 根目录创建 `.venv`，执行 `pip install scripts/`，把命令暴露到 `.venv/bin/`。

## Node.js

- `scripts/` 下放 `package.json`（用 `bin` 字段声明 CLI 入口）、锁文件和源码。
- `setup-env.sh` 在 `scripts/` 下执行 `npm install`，之后软链命令或直接调用 `node scripts/<main>.js`。

## 系统依赖

`ffmpeg` 这类全局依赖在 `setup-env.sh` 里检查，缺失时提示安装方式。

## 凭证与配置

需要 API Key、密钥或环境相关配置的 skill，统一放在 `~/.config/skills/<skill-name>.json`，权限 600。

- 格式：扁平 JSON，字段名对应用途，例如 `access_key`、`endpoint`、`bucket`。
- 解析优先级：环境变量 > JSON 配置文件 > 默认值。环境变量留给 CI/CD 覆盖。
- `setup-env.sh` 首次运行时创建配置模板并 `chmod 600`，提示用户填写。
- Python 代码通过一个 `_cfg(key, env_var, default)` 函数统一读取。
- `SKILL.md` 写明配置文件的路径和格式；凭证由用户填写，agent 不代填、不回显。

## 参考实现

`RookieZoe/skills` 仓库的 `skills/video-captioner/`（Python 加 venv）和 `skills/upload-to-s3like/`（Python flat layout、venv、JSON 配置）。
