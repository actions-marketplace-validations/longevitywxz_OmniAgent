# 团队知识库与图像转录

原来的 `team.retrieval.search` 接口继续运行。团队服务对当前账号授权的文档调用 `team.semantic_index.search_indexed(owner, docs, query)`。它只把原文精确摘录放进 `answer`。单独显示的 `related` 为主题相似的候选材料，可能来自不同年份、主体或口径，须人工复核，不能用作核验通过条件。

## 安装与模型准备

从仓库根或团队发行目录，使用运行网页服务的 Python 3.12 环境安装可选依赖。

```console
python -m pip install -r team/requirements-knowledge.txt
python -m unittest team.test_retrieval team.test_semantic_index team.test_vision
```

OCR 使用 RapidOCR 包附带的 ONNX 权重。语义检索另需[公开的 BGE-small-zh-v1.5 ONNX 量化文件](https://huggingface.co/Xenova/bge-small-zh-v1.5/tree/75c43b069aac4d136ba6bc1122f995fedcfd2781)。不随发行包分发模型。以下 PowerShell 示例只下载模型和分词器，未上传业务数据。

```powershell
$folder = Join-Path $HOME "oa-models/bge-zh"
New-Item -ItemType Directory -Force $folder | Out-Null
$base = "https://huggingface.co/Xenova/bge-small-zh-v1.5/resolve/75c43b069aac4d136ba6bc1122f995fedcfd2781"
Invoke-WebRequest "$base/onnx/model_quantized.onnx" -OutFile "$folder/model.onnx"
Invoke-WebRequest "$base/tokenizer.json" -OutFile "$folder/tokenizer.json"
$env:OA_EMBED_DIR = $folder
$env:OA_INDEX_PATH = Join-Path $HOME "oa-private/vectors.sqlite3"
python -m team serve
```

服务首次加载时核对以下 SHA-256，权重变更后需重启。可在本机用 `Get-FileHash` 单独核验。

| 文件 | SHA-256 |
|---|---|
| model.onnx | `15b717c382bcb518ba457b93ea6850ede7f4f1cd8937454aa06972366cd19bcc` |
| tokenizer.json | `48cea5d44424912a6fd1ea647bf4fe50b55ab8b1e5879c3275f80e339e8fae26` |

## 检索行为

- 默认使用 BM25 和字符向量。启用本地模型后，文本每块最多 384 个字符，重叠 80 字符。CPU 提取 512 维 CLS 向量并归一化，计算余弦相似度。BM25 与向量排名用倒数排名融合，重排时检查关键词覆盖、必备实体及完整句界。每个严格命中项均保留原文字符偏移。
- 语义候选最多 3 篇，每篇最多一块，最低余弦值 0.45。这个值没有经过统计校准。相似度不等于可信度。候选块可能截断上下文，必须查看完整原文。严格命中与语义候选分别评估。
- 按账号、文档 ID、块位置、模型和内容摘要在本地 SQLite 复用向量，默认路径 `workspace-data/vectors.sqlite3`。请求只查询当次宿主提供的文档，不按缓存反查授权。缓存不保存原文，但向量仍按私有数据管理，数据库文件与备份由服务管理员保护。不同部署使用不同的路径。
- 修改或移除文档后，服务应调用 `purge(owner, doc_id)`。索引清理和主数据库删除不在同一个事务，清理异常时返回 False。旧快照并发任务也可能重建旧缓存。维护时可停服移除独立的向量缓存文件以重建，切勿删除主数据库。
- `retrieval.mode` 取 `hybrid` 或 `lexical`，`indexed` / `reused` 为新建与复用块数。依赖、模型或索引不可用，或超过 256 块时，回退到全部文档的词法与字符向量检索。使用单机精确扫描和持久化向量缓存，未实现多机向量库。

## 图片与图表

`team.vision.inspect_image(image_b64, use_vlm=False)` 只接受纯 Base64 单帧 JPEG 或 PNG。上限为 1 MiB、400 万像素，每边 32 至 4096，长宽比至多 12。并发上限为 1。OCR 每张图保留至多 200 个文字区，记录纠正 EXIF 方向后的四角像素坐标、识别置信值、图片原字节摘要和识别文本。按白底处理透明层。

`numbers` 截取 OCR 文本中的前 512 个数字形态字符串。Q1、刻度或年份都可能被提取，不能据此确定柱高与数据对应、单位或变化率。所有识别均返回 `status="REVIEW"` 及 `allowed=false`。当用户明确选择视觉模型且管理员已设 `OA_VLM_MODEL` 时，通过本机 Ollama 的 `127.0.0.1:11434/api/generate` 提交重新编码的图片，提示仅转录。请仅启用已确认离线推理的本地模型，禁止将该地址代理到外部服务。请求指定 CPU，禁止自动跳转，不下载模型。模型输出只放进 `vlm`，不能改变 OCR 或核验决定。适配器用受控回复验证，未实测真实视觉语言模型。

## 测量边界

本次本机 CPU 开发诊断使用 12 篇构造短文、12 条原词、12 条改写、4 条无关查询。每个正例仅指定一篇目标文档，按文档编号评估 Recall@1 和 Recall@3。原词在三路均为 12/12。改写的词法和混合严格摘录均为 0/12，独立语义候选为 12/12。4 条无关问题在严格摘录中均拒答，另有 2 条仍出现语义候选。结果只描述固定小样本，不能推断业务召回率或普遍算法收益。单张构造图表 OCR 实测识别出 120、150，同时提取了 Q1 和 Q2 中的数字，均须复核。
