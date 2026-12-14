# 报告核验 · Report review

[安装 / Install](installation.md) · [字段与上下文](contextual.md) · [计算与一致性](insights.md) · [文件格式](export-formats.md) · [Developer console](developer-console.md) · [Classic workspace](studio-guide.md)

## 用自己的文件核验

1. 从工作台选择“检查自己的文件”，将 Excel 与 Word 一起拖入，或先选原表，再粘贴报告。只有报告时可直接进入“内部一致性”，查找同一指标的不同表述。浏览器官网的 CSV 示例与本机 Studio 的文档处理范围不同。
2. 确认推荐的工作表和列。地区、时间、版本等用作条件。销售额、利润等可以同时选为指标。保留区分记录所需的全部条件，否则可能合并不同记录。支持一个共享单位列，多个计量口径请分开核验。其他表按字段名和完整条件匹配。若只有辅助表含目标行，请切换主表。
3. 默认同时检查数值和引用。R1 指当前表的首条数据记录，Excel 坐标按实际物理行显示。只关心数值时，可勾选“只核对数值”。仍会检查已有的显式引用、语义限定与来源冲突。该模式下通过的无引声明会注明未添加引用。
4. 选择只检查、建议修正或自动修正。检查每条声明的来源和继承条件。可关闭继承，也可对单项撤回并复核。J / K 切换待办，点击正文定位单元格。“接受并处理下一项”与批量预览都会重新核验。明确单一来源可同时建议改值和补引。缺单位、含糊指代、冲突或无法识别的段落仍需人工判断。
5. 查看计算明细、内部冲突和未覆盖段落。自动复算使用主表及支持的明确句式。也可以[手工复算](calculations.md)。同一报告没有发现内部矛盾，只能说明未检出冲突。请勿据此推断原始数据正确。
6. 复制摘要或下载 Word、带修订痕迹的 Word、Excel 证据、PDF 摘要、JSON 或 ZIP。ZIP 内含原稿、修订稿、HTML 修改记录、Excel 和 JSON。另两个格式单独下载。导出会对当前文本复核。Word 主要处理正文和表格段落，手动改写原文会切换为纯文本，更新原表的保留规则见下文，交付前请打开检查。

## 复用、协作和版本

- 证据库支持复用表格和更新主表。手动选取新版后自动复核上次修订稿，保留旧项目和旧批注，展示证据、数值、引用和判定变化。工作表和列必须一致。版本对照按声明顺序排列，段落增删或重排后请检查原文。
- 浏览器不在后台监控文件。需要按目录运行时参见[定期检查](schedule.md)。项目保存在当前浏览器和端口，换设备、端口或浏览器不自动同步。
- 模板按同名、同序字段复用。批注文件按原表、映射和原文匹配。审阅人姓名为自填信息，导入批注不会采纳其他人的通过结论。共享前请确认文件中的数据适合交给接收方。
- XLSX 隐藏工作表不参与检查。公式与错误单元格保留原文供审阅，无法作为已观测的数值使用。Word 和 PDF 补充段落可用于人工说明。

## Check a report

Drop Excel and Word together, or paste a report after selecting a CSV. Confirm the primary sheet, every identifying key, one or more metrics and an optional shared unit. Each sheet numbers data records from R1. The evidence pane shows physical cell coordinates. Inspect inferred context per claim. In values-only mode missing citations are optional. Existing citations still have to match. Use J and K to review open issues, preview proposed edits, undo changes and recheck before exporting.

Without a source, use Consistency to find possible disagreements. With a source, inspect recomputed results and uncovered passages separately. Formula cells and document passages need human review. Exports reflect the selected scope. Check Word formatting and pending items before sharing.

Projects stay in the current browser and origin. Choose an updated file in Evidence to create a new checked project while retaining the previous one. Version comparison follows statement order. Inspect insertions and reordering manually. Share mappings only across matching column layouts. Notes require matching source data, mapping and original text. Names are self-declared and shared decisions require review.

## Reading the exported decision · 如何理解导出状态

In the JSON report, `entries[].code` records the original check, `entries[].recheck` checks the revised text against the primary table, and `entries[].status` includes cross-source and manual evidence. Read `metadata.complete` together with the mode, uncovered passages and computation results.

原始错误看 `code`，修订后的综合判定看 `status`，主表重验看 `recheck`。整份报告是否满足所选范围看 `metadata.complete`。人工补证、未覆盖、未解决计算或内部冲突均需要额外确认。

## 0.10.0 · 逐项复核

按 J / K 跳到前后待办。点击“改引并下一项”后重新核验整份报告，仍有问题时保留在列表中。更正引用不会替你确认缺失的单位。R1 指第一条数据，Excel 的标题行单独计入物理位置。

选择“更新原表”时，工作表名和列必须一致。原项目保留，当前修订文本在新快照上全量复算。点“仅看受影响项”筛选发生变化的值、状态、原文、证据或计算依赖，筛选不降低核验范围。增删或重排声明需要对照版本表，系统按顺序比较。变更口径请先确认字段，新版本不沿用旧人工审批。

点未覆盖句，填写审阅人、证据位置及解释，可另选附件。仅保留附件名称与 SHA-256。点“复核清单”可下载独立 JSON，内含人工说明、声明位置及已选证据。清单可能包含原文，分享前应自行检查。附件和人工说明均不把未覆盖句变成自动通过。核验记录保存在本浏览器当前来源的 IndexedDB。


## 0.11.0 · 跨期复核

1. **旧项目先重查**。0.10.0 的“同比没有增长”等表达可能被错误通过。用同一浏览器、同一端口打开项目，工作台会重新核对旧结果。旧下载文件保持不变。仅留有旧文件时，请重新导入来源和正文。
2. **逐项处理**。核对金额、方向和变化幅度。[年度关系](semantic33.md)遇到否定、预测、区间、基期为零或单位不一致时交给人工。每轮预演最多八个新建议。只展示经副本重查的修改，组合接受后整稿再核验。缺单位等问题即使改正引用也要继续复核。
3. **更新原表**。选择同列、同工作表名的下期文件。创建新项目并回读上期修订正文，能够沿用的 Word 保留为本期底稿。必要时选择重新上传正文相同的 Word、按纯文本继续或取消。旧项目仍可查看。仅看受影响项会筛选有变化的声明，底层仍检查整篇。
4. **本期变化**。在我的项目查看原表摘要、变化前后的证据和受影响声明。过往意见列为需重新确认，不自动移交审核结论。两版按提取顺序对照，增删、改写或换序请人工查看。
5. **交付预览**。并排查看修订、仍缺依据的句子和 Word 回读状态。新项目的 ZIP 中原始报告是当期底稿。需要最初上传文件时在预览中单独下载。页眉、图形、域、分页和外部对象仍须在目标办公软件中复核。浏览器本机存储容量有限，请保留原始文件和每期导出件。
6. **范围**。数值通过数量不包含未覆盖句。后者仍占用待处理总数。仅数值模式、人工补证和有未覆盖片段的报告均提示复核。已保存的人工说明只随单独的复核清单提供。

## 0.12.0 · 连续复核

1. 从工作台、我的项目或逐句页打开「新一期」。新原表要保持工作表名及列顺序。可使用新 Word 或粘贴正文，留空则沿用上次修订稿。辅助表默认沿用，口径改变时请新建项目重新选列。
2. 「本期变化」按主体、期间、指标和计算关系匹配两份不同顺序的文稿。缺失或重复身份不强行配对。同一份报告更新原表时沿用原声明顺序。上期声明或未覆盖内容缺失时，导出稿会标记范围需复核。跨期换了报告口径也可能触发复核。这一检查使用本机项目提供的上期清单，无法证明所有应写内容都已提交。
3. 「连续复核」沿当前项目分支查看各期的核验、影响项和计时。可从历史项目另开一期。删除本地上级记录后，只展示可读部分。下载摘要只保存指纹、数量、版本与时间，不含报告或批注原文。指纹仍可关联相同文件，请按使用许可分享。
4. 自愿开启「复核计时」后，记录当前标签页可见的经过时间。离开核验页或隐藏页面自动暂停。未开启的记录显示未计时。该值可能包含阅读间隙，也可能遗漏在其他应用中的核对时间，不能直接作为实际节时。
5. [期间核验](periods.md)支持年、季度、月分列的同比和环比。当前行相同也要重核基期、单位和主体。

For recurring work, open **Next period**, provide a matching source and optionally a new Word file or text. Check omissions and the impact on calculations before export. **Review cycles** shows the selected branch and opt-in foreground time. Timings do not establish net labor savings.
