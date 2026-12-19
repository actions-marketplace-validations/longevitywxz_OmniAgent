# Install OmniAgent / 安装与启动

## Windows x64

从 [GitHub Releases](https://github.com/longevitywxz/OmniAgent/releases) 选择同版本的 **OmniAgent-Setup-0.16.0.exe** 和 SHA256SUMS.txt。下载后可在 PowerShell 执行 `Get-FileHash .\OmniAgent-Setup-0.16.0.exe -Algorithm SHA256`，逐字核对摘要。安装程序未签名，请遵守本机软件安装策略。

1. 双击，核对提示中的版本和目录，确认安装。当前用户安装到 `%LOCALAPPDATA%\Programs\OmniAgent\0.16.0`，创建开始菜单快捷方式并启动工作台。不需要管理员权限、Python、Git 或联网下载依赖。适用 Windows 10/11 x64、.NET Framework 4.8 和系统浏览器。
2. 在浏览器选择自己的 Excel 或 CSV 和报告。终端显示本机地址。默认端口 8765，占用时在后续 20 个端口中选择空闲位置。相同安装路径及版本的服务可以复用，保留的项目与浏览器及端口有关。
3. 按 Ctrl+C 停止服务。下次从开始菜单或安装目录的 **OmniAgent.cmd** 打开。开始菜单快捷方式失败时，直接运行该文件。
4. 卸载前先导出需要保留的结果并停止服务。在安装目录双击 **Uninstall.cmd**，输入 y 确认。卸载按清单校验，跳过已修改或自行添加的文件，不清除浏览器保存的项目。升级使用新版本目录。同版本已存在时拒绝覆盖，先打开已有版本或卸载再装。

Desktop bundle includes the SDK, Studio, document readers and a private CPython runtime. Double-click the installer, confirm the destination, and leave the terminal open while using the workspace. Run **OmniAgent.cmd** to reopen it. Close Studio before using **Uninstall.cmd**. The optional OCR, local model engines, paid model services and third-party agent SDKs are separate. Example paper PDFs are excluded.

For a portable installation without shortcuts or auto-launch, run the following from a terminal. Choose a **new** folder. To retain browser projects use the same port.

```powershell
.\OmniAgent-Setup-0.16.0.exe --portable "D:\Apps\OA-0.16.0"
D:\Apps\OA-0.16.0\OmniAgent.cmd --no-browser --port 8766
```

For a source checkout on Windows the optional [source launcher](启动说明.md) still uses an existing Python environment.

## Python 3.11+

For 0.16.0 download the wheel from the [GitHub release](https://github.com/longevitywxz/OmniAgent/releases/tag/v0.16.0) and run the following commands in its directory.

Use a virtual environment. From 0.10.0 onward both the SDK and the workspace code ship in one wheel. Choose the Studio extra for the local server and document readers. On an older release, install from the matching source checkout instead.

```sh
python -m pip install "./omniagent_evidence-0.16.0-py3-none-any.whl[studio]"
omniagent doctor
omniagent demo
omniagent studio
```

The light install `python -m pip install omniagent-evidence` uses the standard library for core verification. Adding Studio to an existing environment uses the same extra shown above. From a source checkout run `python -m pip install ".[studio]"`. Use `omniagent studio --no-browser --port 8766` to select a different local port without opening a browser. Check `omniagent --version` if your shell finds an older environment.

| Command | Use |
|---|---|
| `omniagent demo` | Verify a draft, detect a changed reference and recheck the correction offline. |
| `omniagent doctor --json` | Inspect dependencies and run a sample verification. |
| `omniagent studio` | Open a local workspace using the installed Studio extra. |
| `omniagent check --help` | Check a table or README, equivalent to `oa-check check`. |
| `omniagent serve --port 8787` | Start the local REST API, equivalent to `oa-rest`. |
| `omniagent mcp --config host-policy.json` | Start stdio using your host policy and the optional `[mcp]` extra, equivalent to `oa-mcp`. |

For CLI and MCP examples see the [integration guide](connectors.md). From a checkout this deliberate mismatch returns exit code 1 and identifies line 7.

```sh
omniagent check --source connectors/results.csv --claims connectors/README.md --keys model:model,version:version --value accuracy:accuracy --citation ref --format github
```

## Docker Compose

Use Docker with Linux containers and Compose v2 or newer. From the repository root run the following. The first build downloads the public Python base and dependencies. No image push or account credentials are required.

```sh
docker compose up --build --wait
docker compose ps
docker compose exec studio omniagent demo
```

Open [localhost](http://127.0.0.1:8765/). The service runs as a non-root user. Compose publishes a single port on host loopback, uses a read-only root filesystem and keeps temporary files in memory. It mounts no host directories. For a different port, set `OMNIAGENT_PORT` to the same available value for all Compose commands, for example `$env:OMNIAGENT_PORT=8766` in PowerShell. Use that exact port in the browser. Restrict this single-user service to the local machine.

```sh
docker compose down
```

A Docker Library mirror can be selected at build time when Docker Hub is unavailable.

```sh
docker compose build --build-arg PYTHON_IMAGE=public.ecr.aws/docker/library/python:3.12-slim
docker compose up --no-build --wait
```

## Building the Windows distribution

Use a Windows x64 Python 3.12 environment with pip, build, setuptools 77+ and .NET Framework 4.8. Build from a clean checkout with an output directory outside the repository. The builder downloads the [CPython 3.12.10 embeddable archive](https://www.python.org/downloads/release/python-31210/) and locked win64 wheels. SHA-256 checks are required. Use `--offline` after populating the cache. The payload includes the CPython license, wheel distribution metadata and third-party license files.

```powershell
python -m build --wheel --outdir ..\oa-dist
python scripts/windows/build.py --out ..\oa-dist --wheel ..\oa-dist\omniagent_evidence-0.16.0-py3-none-any.whl
python scripts/windows/smoke.py ..\oa-dist\OmniAgent-Setup-0.16.0.exe
```

Run the smoke test from a Python environment with the Studio dependencies. It tests the portable setup, starts the embedded runtime without a system Python on PATH, checks live Excel and Word imports and a correction flow, verifies launcher reuse, then tests the uninstaller with an unlisted file. The temporary directory retains that test file as evidence. The graphical confirmation, menu shortcut and browser auto-open require a separate desktop check.
