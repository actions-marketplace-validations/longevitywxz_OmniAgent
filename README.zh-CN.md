<p align="center"><img src="docs/cover.svg" width="100%" alt="OmniAgent 提交前，把报告与原始数据逐项对照"></p>

<p align="center"><b><a href="https://longevitywxz.github.io/OmniAgent/">在线体验</a>　·　<a href="team/README.md">团队部署</a>　·　<a href="docs/mcp-catalog.md">MCP 接入</a>　·　<a href="https://github.com/longevitywxz/OmniAgent-Runtime">独立 Agent</a>　·　<a href="README.md">English</a></b></p>

**草稿数字正确，导出的文件里也正确吗？** 用交付给读者的实际文件核对原表，查看错值、错引和缺失项。

| 想做什么 | 从这里开始 |
|---|---|
| 核对终稿 | [JSON、CSV 和 Markdown](docs/delivery.md) · [Excel、Word、PDF 和短文](docs/final-files.md) |
| 复现实验 | [TabFact 外部评测](docs/external60.md) · [288 个构造样例](docs/delivery-suite.md) |
| 部署到团队 | [工作台与权限](team/README.md) · [项目运行说明](team/operations.md) |

**[从 GitHub 下载 0.16.0](https://github.com/longevitywxz/OmniAgent/releases/tag/v0.16.0)** · [查看 96 题开发回归](https://longevitywxz.github.io/OmniAgent/benchmark.html#cross) · [在本地比较自己的系统](https://longevitywxz.github.io/OmniAgent/benchmark.html#compare)

本版通过 GitHub 提供。可选 Windows 安装程序，或下载 wheel 并在下载目录运行以下命令。下文的 PyPI 快速安装会获取该渠道已发布的版本。

```sh
python -m pip install "./omniagent_evidence-0.16.0-py3-none-any.whl[studio]"
omniagent studio
```

[试一份销售简报](https://longevitywxz.github.io/OmniAgent/) · [直接检查我的 CSV](https://longevitywxz.github.io/OmniAgent/#local) · [下载 Windows 安装包](https://github.com/longevitywxz/OmniAgent/releases/latest) · [开发者接入](docs/connection-lab.md) · [English](README.md)

**旧报告复查提示**　如果在 0.10.0 中核验过含“同比没有增长20%”等否定表达的报告，请在 0.16.0 重新打开项目并导出。已下载的文件不会自动更新。[查看逐句评测和 48 份报告回放](https://longevitywxz.github.io/OmniAgent/benchmark.html) · [复跑说明](docs/measurements.md)

[![草稿正确，最终引用被改写，重新核验并修正](docs/clips/preview.gif)](https://longevitywxz.github.io/OmniAgent/)

| 我想完成的任务 | 从这里开始 |
|---|---|
| 核对周报 | [试改一处错引和一处金额](https://longevitywxz.github.io/OmniAgent/)，或[在本机导入 Excel 和 Word](docs/workspace.md) |
| 维护模型成绩 | [查看示例 PR](https://github.com/longevitywxz/OmniAgent-Action-Example/pull/1)，对照版本和数据划分 |
| 接入 Agent | [运行终稿核验](examples/report_gate.py)，在开发者控制台导出回归断言 |

## 30 秒体验

普通用户可直接使用浏览器内的两表核验。Windows x64 用户可下载 `OmniAgent-Setup-0.16.0.exe`，双击后按向导操作，无需预先安装 Python。安装包未签名，请对照同版 SHA256SUMS.txt 并遵循本机软件安装策略。[完整安装与 Docker 指南](docs/installation.md)

开发者可用 Python 3.11 或更高版本从 [PyPI](https://pypi.org/project/omniagent-evidence/) 安装。

```sh
python -m pip install omniagent-evidence
omniagent doctor
omniagent demo
```

## 核对一份报告

```sh
python -m pip install "omniagent-evidence[studio]"
omniagent studio
```

拖入 Excel 和报告，选择工作表与字段，逐项处理差异。缺少单位时，即使修正引用，也会保留待确认状态。导出包内含原稿、修订稿、修改记录、逐项证据和 JSON 结果。[工作台操作与边界](docs/workspace.md) · [计算核验](docs/calculations.md) · [批量和定期任务](docs/schedule.md)

## 接入已有应用

- [SDK](docs/report-sdk.md) 与 [Gate](docs/gate.md) 支持单表或多来源的最终核验，`EvidenceGuard` 可包装已有 Agent。
- [开发者控制台](docs/developer-console.md) 支持表单、JSON、代码生成、运行轨迹与健康检查。
- [GitHub Marketplace](https://github.com/marketplace/actions/omniagent-evidence-check) 可用于 PR 检查。[真实错引示例](https://github.com/longevitywxz/OmniAgent-Action-Example/pull/1)
- [接入矩阵](docs/connectors.md) · [生态组件](integrations/) · [六路运行实录](https://longevitywxz.github.io/OmniAgent/clips/)

## 案例与评估

[销售报告修订](docs/clips/sales.mp4) · [草稿与最终输出](docs/clips/agent.mp4) · [PR 定位](docs/clips/pr.mp4) · [案例库](docs/awesome.md)

48 份构造报告中，沿用最后一次工具判断误放 2 份、误拒 2 份。严格手写连接、SDK 和最终宿主核验均判对，手写连接更快。这组结果不能推断自然错误率。自动判断以明确的来源和条件为前提，未覆盖片段、人工补证和跨表冲突都需单独复核。

[架构](docs/architecture.md) · [性能](docs/measurements.md) · [路线](docs/roadmap.md) · [贡献](CONTRIBUTING.md) · [Apache-2.0](LICENSE)
