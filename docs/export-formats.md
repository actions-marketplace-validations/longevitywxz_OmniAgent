# Export formats · 下载核验结果

Choose a single file for delivery or the ZIP for the original and the audit record together. Files are built locally in memory. Review the unresolved items before sharing. The export describes checks run by Studio. Word text readback checks whether the export preserved the intended text.

| Format | Contents |
|---|---|
| `docx` | 修订后 Word。页脚说明所选项目是否匹配，未通过时提示需复核。 |
| `tracked` | 含 Word 原生插入、删除记录的 DOCX。在 Word “审阅”中显示所有标记，再逐项接受或拒绝。 |
| `xlsx` | 证据明细、逐字段核对、来源关联、未覆盖片段、导出说明。存在计算或冲突时增加相应工作表。 |
| `pdf` | 单页中文核验摘要，适合转交管理人员。包括覆盖范围、人工确认、已修正并重新匹配的错误数、计算结果和冲突提醒。 |
| `json` | 完整声明、覆盖范围、重新核验状态、导出说明和摘要。 |
| `zip` | 默认五件套，包含原始和修订后 Word、修改记录 HTML、证据明细 XLSX、核验结果 JSON。修订痕迹版和 PDF 单独下载。 |

## 如何读懂状态

- `code` 描述改动前的声明，`status` 为当前综合判定，`recheck` 是依据主表重新运行的结果。人工补证、单位未确认、来源冲突与未覆盖内容要分别核对。
- 修正次数仅计入已有改动、当前判定和主表重验均匹配的声明。单独改引用但单位仍待确认的记录不会计为成功修正。
- 启用“仅核数值”时，Word 和 PDF 会显示不要求引用。计算复核与报告内部冲突在摘要中单列。完整记录见 JSON 的 `metadata.insights`。摘要中的数值核验不涉及报告因果关系或主观判断。
- Excel “来源关联”中的原表单元格使用已有坐标，或由主表字段索引和实际工作表行号计算。缺少定位信息时留空。辅助表可能使用不同列序。传入的来源公式按文本存储，导出时不会执行。实际公式识别受导入器支持范围限制。

## Word 和 PDF 边界

Word 修订标记记录本轮改动，署名为 OmniAgent。导出时按接受全部和拒绝全部两种视图分别对照修订正文和原文。无改动时不添加虚构标记。重新导入支持的行内修订时读取接受后的文本；再次导出只保留新一轮改动。既有复杂修订需在 Word 中处理后再导入。

尽量保留段落、表格、文字样式和页眉页脚。段落数量等结构变化可能触发纯文本重建，导出会提示复查版式。原文与上传的 Word 不一致、接受或拒绝修订后的读回内容不符时停止导出。正文比对不涵盖浮动文本框、页眉页脚、脚注或图形中文字。请单独核对复杂布局。原始文件不会被写回。

PDF 使用预定义 Adobe GB1 中文字体映射，阅读器需能显示简体中文。未内嵌系统字体。生僻字、非基本多文种平面字符或特殊符号可能无法显示。摘要最多列五条待处理或未覆盖记录，计算与冲突各列两条，过长内容会截断。完整信息请另行下载 JSON 或 ZIP。摘要底部是修订正文的 UTF-8 SHA-256。

## 本地开发接口

在源码目录安装 Studio 依赖后运行。以下示例传入未完成的状态，导出时会继续提示需复核。

```python
from studio.revision import bundle, read_docx

old = "Amount 120 [R2]"
new = "Amount 120 [R1]"
raw = bundle(old, new, [], metadata={"complete": False}, format="tracked")
assert read_docx(raw) == new
```

在安装的 wheel 环境中，模块路径为 `omniagent.studio.revision`。调用方负责提供已核验的正文、记录和元数据。导出器不会将文本比对结果当作证据判断。
