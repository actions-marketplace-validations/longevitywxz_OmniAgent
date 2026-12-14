# OmniAgent 0.11.0 接入与生态

从 [GitHub Releases](https://github.com/longevitywxz/OmniAgent/releases/latest) 下载独立组件。Python SDK 通过 PyPI 提供，GitHub Action 可在 Marketplace 使用。Office 等扩展为自建安装文件，需要在目标应用中配置。

## EvidenceGuard

```python
from omniagent.guard import EvidenceGuard

guard = EvidenceGuard.from_file('examples/guard_fixtures/results.csv',
                                keys=['model','version'], value='accuracy')
def existing_host(task_prompt):
    return [{'model':'Model A','version':'v1','accuracy':'91','ref':'1'},
            {'model':'Model A','version':'v2','accuracy':'91','ref':'2'}]
result = guard.run(existing_host, task='生成完整模型评测报告', max_retries=2)
assert result.allowed
print(result.report, result.evidence, result.verification)
```

主工程导出后也可从omniagent导入EvidenceGuard。CSV／TSV只用标准库；XLSX使用现有intake和可选openpyxl。多非空工作表必须显式指定sheet名称或0基索引；公式和错误格保守拒绝。来源读取后冻结，evidence区分原文件sha与标准化Table摘要，保留sheet与行位置。

expected默认完整源的唯一身份组；源身份未知时不偷偷省略。可由宿主显式传expected缩小范围，scope会标明。keys必须选齐必要条件，不自动推断版本／数据集。Table最多1MiB、2000行、32列，Guard列名最多128字符，证据提示最多8MiB。

run与await arun支持max_retries（默认2，最多初稿加2次修正）和timeout（默认总计60秒）。重复错误提前停止，源冲突／缺测量／格式未决转人审。不会自己把ref改成建议；每份修正由宿主生成后再次核验实际最终记录。GuardResult只读，report仅通过时有独立记录副本，拒绝时为null；verification／history保留全部决定。没有外部发布动作。

实际支持invoke／ainvoke消息宿主、同步／异步callable和OpenAI Agent／Runner。messages只取最后一条真实assistant输出，不扫描先前成功工具；末项为tool，或最终内容与旧structured_response冲突时拒绝。只核验完整JSON记录数组，不从散文中偷偷抽几个数字后声称全文通过。工具模式可由宿主显式适配为最终数组。

事件循环内用arun。超时限制前台等待和输出授权，不强杀不合作的线程／Python代码；宿主自身费用和外部副作用由宿主负责。示例中使用的模型为明确标注的受控离线fixture，无付费、GPU或服务商调用。

```text
python -B -m examples.guard_frameworks deepagents
python -B -m examples.guard_frameworks langchain
python -B -m examples.guard_frameworks langgraph
python -B -m examples.guard_frameworks openai
python -B -m unittest tests.test_guard tests.test_guard_frameworks -v
```

实际测试版本：Deep Agents0.7.49、LangChain1.6.0、LangGraph1.3.3、OpenAI Agents0.27.0、openpyxl3.1.5。四个真实宿主均先返回错引，再根据反馈生成正确最终数组，第2次通过。

## JavaScript／TypeScript

独立脚本 docs/oa-browser.js 可直接在网页中使用，CSV 运算发生在浏览器内存中。

```html
<script src="oa-browser.js"></script>
<script>
async function check() {
  const result = await OmniAgent.auditTables({
    source:'model,version,accuracy\nA,v1,91\nA,v2,91\n',
    claims:'model,version,accuracy,ref\nA,v1,91,R2\n',
    keys:[['model','model'],['version','version']], value:['accuracy','accuracy'],
    unit:null, citation:'ref', requireCompleteCoverage:false,
  });
  console.log(result.allowed, result.rows[0].code);
}
check();
</script>
```

parseCSV同步返回columns／rows／lines；auditTables异步只为本地SHA256，不调用fetch。支持BOM、引号／换行、CSV／TSV，映射可为表头或0基索引。普通十进制精确比较，不用浮点；整数和小数各最多128位，科学计数／非有限／千位格式保守拒绝。文本原样比较，单位不换算，错版本同值和同组冲突／缺单位均不能通过。

scope固定local-csv-basic。默认核验提交行，coverage披露未核验源组和未知身份；requireCompleteCoverage开启完整源身份覆盖并拒绝重复答案。不是自然语言／公式／多文件Gate核验。字符串sha绑定提供给库的UTF-8文本；对象输入重新编码为canonical-table并标明sha_scope，不冒充原始文件字节签名。

Node包名@omniagent/evidence，安装本地tarball后可调用同一auditTables、同步parseCSV及EvidenceClient：

```js
import {EvidenceClient} from '@omniagent/evidence';
const client = new EvidenceClient('http://127.0.0.1:8787');
const records = [{model:'Model A',version:'v1',accuracy:'91',ref:'1'}];
const result = await client.verifyReport(records);
console.log(result.allowed ? result.output : result.code);
```

submitReport返回job_id／report_id；getJob／getReport读取既有REST临时结果。另有verifyClaim／findEvidence／compareTables。已用真实Node客户端调用真实Python REST验证通过、拒绝和任务读取。浏览器跨域REST仍需宿主网络／CORS配置；Pages离线模式不需要REST。

## 可构建安装包与验证边界

| 组件 | 安装包 | 已实测 | 未实机 |
| --- | --- | --- | --- |
| JS／TS | omniagent-evidence-0.11.0.tgz | TypeScript7.0.2构建、2000行、独立浏览器 VM，早期版本曾通过真实 REST 联调 | 未发布npm |
| n8n社区节点 | n8n-nodes-omniagent-0.11.0.tgz | 真实n8n-workflow3.5.3类型编译与执行，拒绝默认阻断 | 应用UI安装；非官方节点认证 |
| VS Code | omniagent-evidence-0.11.0.vsix | 官方vsce打包、真实API声明检查、原Markdown行诊断逻辑 | 扩展宿主侧载 |
| Chrome／Edge MV3 | omniagent-browser-0.11.0.zip | 构建、仅activeTab/scripting、显式用户选区及离线逻辑 | 扩展管理页安装 |
| Excel／Word | omniagent-office-0.11.0.zip | 两清单经官方工具本地解析、Office API 类型检查和任务窗格构建，0.9.0 版清单曾通过官方在线校验 | Office侧载与批注写入 |
| Dify | omniagent-evidence-0.11.0.difypkg | 官方 CLI 0.6.17 打包，解包后用 dify-plugin 0.11.1 注册并执行工具 | daemon侧载、Marketplace签名发布 |

Office清单版本1.0.0.0是官方验证要求的最小宿主版本，产品显示和发行件仍为0.11.0。ZIP有已构建dist，任务窗格使用HTTPS localhost:9443；serve.mjs只读取操作者显式提供的证书，不生成或安装证书。自行上传Excel／Word XML清单。读取显式选区快照，Word支持原生单表和结构化文本，Excel检查显示值，不复算公式。仅点击评论才写本地批注，不改数值；报告变动须重查。Excel评论需ExcelApi1.10，Word需WordApi1.4。

浏览器扩展不读整页或后台历史，不上传文件。VS Code只读主动选择的来源，输出Problems诊断，不执行项目脚本或修改报告。未选字段、其他表和正文明确未核验。

n8n失败默认抛错。显式Continue On Fail时返回allowed:false、output:null，下游必须保留拒绝。容器localhost不等于主机，地址由操作者配置。Dify包使用管理员Bridge policy，不是Gate Policy；工具只有records_json，vendor自带当前核心，可离线加载随包提供的 OmniAgent 核心。按实例组织策略上传本地包，不自动更改安全设置，不承诺Marketplace签名。

## 源码构建

```text
npm install --prefix YOUR_ISOLATED_TOOLCHAIN --ignore-scripts typescript@7.0.2 @vscode/vsce @types/vscode @types/node @types/office-js n8n-workflow@3.5.3 office-addin-manifest
node integrations/build.mjs YOUR_ISOLATED_TOOLCHAIN/node_modules YOUR_BUILD_LOG_DIRECTORY
node --test integrations/js-sdk/test/local.test.cjs integrations/test/ecosystem.test.cjs
```

外部toolchain的n8n测试进程需NODE_PATH指向其node_modules；也可在integrations的private项目安装构建依赖。各子目录README给出单独构建／打包方法。源码构建复制根LICENSE，不安装用户插件或用户证书。Dify官方CLI只做本地package，没有publish或daemon调试连接。

表中单独列出已验证的接口和仍需在实际客户端完成的操作。
