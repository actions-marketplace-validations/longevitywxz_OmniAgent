# Report review · 报告复核

[Install / 安装](installation.md) · [Sales walkthrough](clips/sales.mp4) · [Developer console](developer-console.md) · [Classic workspace](studio-guide.md)

## Check a report

1. Drop an original Excel or CSV file. Choose its worksheet. Each table has its own R1, the first data record after the header. Keep every identifying column, one value and an optional unit. Ignoring conditions may merge unrelated observations.
2. Paste the report or drop a DOCX into the text area. The importer reads main-body text, including table paragraphs. Open the structured table separately from its narrative. Additional tables are matched by field name and all chosen keys. Select a different primary sheet if a claim belongs there. PDF and Word passages can inform human notes. They do not authorize numeric claims by themselves.
3. Select check only, suggest or automatic. Automatic edits require a simple statement and an unambiguous supporting value or citation. A corrected citation can still leave a unit pending. Use J and K to visit open issues, point at a highlighted claim to see its source and click its citation to scroll to the row. Compare the original and revision, apply or undo changes.
4. To record external evidence, enter your name, the verified unit and a specific source or reason. To resolve a cross-file discrepancy, record why the selected primary source applies. Manual evidence stays visible, including contradictory sources, and never counts toward an automatic all-clear. Ambiguous or skipped statements stay in the revision.
5. Review the full text before delivery. A ZIP contains original and revised Word files, an HTML change log, an XLSX evidence workbook and JSON. The server reruns the checks at export. For an unchanged DOCX upload the original bytes are preserved. Edits to the input box establish a new plain-text original. See the JSON export notice for formatting fallback. Unsupported document parts, layout and subjective prose require a human.
6. Each check saves a local project in this browser and origin. Resume from Workspace. Select Projects for evidence, version comparison and deletion. Classic projects remain available under Help → Classic workspace. This does not synchronize between ports, devices or browsers.

## Collaborate by file

Save a field mapping and export the team rules in Templates. Review the field names before reuse. Column order and names must agree. Share a notes file with another reviewer working from the same source table, mapping and original report. Names are self-declared. Comments are merged without accepting the sender's conclusions. Shared files and reports may include personal data. Exchange them only with authorized recipients. There is no identity service, real-time synchronization or permission server.

## 中文操作

1. 拖入 CSV 或 Excel，选主表与工作表。R1 从首条数据起算。选齐条件列、一个数值列及可选的单位列。其他文件按同名字段与完整条件匹配。若只有辅助表含目标行，请切换主表并复核。文档摘录仅用于人工补证。
2. 粘贴报告，或将 Word 拖至文本框。选择只检查、建议修正或自动修正。点击引用编号定位原表，悬停声明高亮单元格，用 J/K 查看异常。修改引用不会补造缺失的单位。
3. 人工补证需审阅人和依据，跨来源冲突需明确选用主表的理由。未覆盖和人工项独立显示。按当前文本重查后生成五份文件。若原文被手动编辑，将用当前输入重新生成原稿。Word 主体支持段落和表格，格式重建提示见 JSON。请人工检查页面布局和未覆盖内容。
4. 复用规则请从模板页导出与导入。批注按原始表内容、字段映射和原文匹配，文件交换不会导入别人的通过结论。项目历史保存在当前浏览器及当前端口，换电脑或换端口不会自动同步。请在项目页按需删除本地记录。
5. [复算](calculations.md)可手工指定来源引用，增长率按先旧后新。复算结果独立展示，不改变正文状态。[定期任务](schedule.md)只在你明确运行时检查指定目录。

## Reading the exported decision · 如何理解导出状态

In 核验结果.json, entries[].code records the original check, entries[].recheck checks the revised text against the primary table, and entries[].status includes the current decision with cross-source and manual evidence. Use metadata.complete for the whole selected scope. A corrected citation may still require unit review. The revised Word footer marks open reviews. Forward the whole ZIP so readers can inspect the evidence.

原句错引时 code 会保留 CITATION_KEY_MISMATCH。修订后看 status，主表独立重验看 recheck。只有自动匹配全部声明且没有未覆盖片段时 metadata.complete 才为真。修订稿页脚提示当前范围或复核要求，转发时请附上完整核验包。
