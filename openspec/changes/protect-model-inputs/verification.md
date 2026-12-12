# 本地阶段验收

代码截至 0aa3f26，macOS，DSH 0.2.2-rc.5，Python 3.13.12（/private/tmp/aimem-env/bin/python），openpyxl 3.1.5，Node 26.14.0。合成样本。未归档。

| 命令 | 实测结果 |
| --- | --- |
| python -m unittest discover -s tests -v | 21 项通过，含真实 HTTP 接收和文件读写 |
| npm test | 2 项通过，客户端触发与 owner RPC 模拟 |
| python -m tests.dsh_probe | 真实 headless，两轮模拟供应商请求，退出 0 |
| NATIVE_ROUTE=1 python -m tests.dsh_probe | 真实 headless 加载 index.js 注册的 provider，两轮均使用专用凭据，退出 0 |
| ruff check . 和 openspec validate protect-model-inputs --strict | 通过 |

| AC | 可复现证据与判断 |
| --- | --- |
| 01 | tests/test_rules.py 的 test_phone_variants 覆盖 8 前缀 × 6 分隔 × 2 分组 × 2 宽度。test_groups、test_variants_extra、test_label_overrides、test_boundaries、test_per_type_negatives 和 test_negative 对 V1 至 V8 各类列举的正例均未漏检，负例均未误改。test_scope 验证同形订单另用代号。15 位银行卡与历史身份证可能同形，有列名时以列为准。无标签时仍可能错分类，未测真实分布和所有格式组合。 |
| 02 | tests/test_gateway.py 检查多轮、错误、转义 JSON、长整数、换会话、模拟重试、拒绝附件、重定向、断网和过滤故障。tests/dsh_probe.py 对接收端两轮分别检查八种代号、历史一致性、工具状态和无原值。AIMem 见下方专项记录。标题、压缩、子代理及真实外部模型未验证。 |
| 03 | test_callback 验证局部遮罩不可比、跨范围代号失效、同号不同写法一致。test_tables 验证 3 行订单、2 个不同号码、金额 42.5 和客户关联列。Analysis 消费端待单独验收。 |
| 04 | tests/test_lookup.py 真实回环 CRM 收到一次正确号码，5 个并发只有一次成功。过期、拒绝、换会话、换站、重放拒绝。只回传状态。独立 HTTP 客户端无浏览器页面。实际企业接口未验证。 |
| 05–07 | tests/test_files.py 六种格式往返，检查原件哈希、隐藏行列和表、精度受损数字、公式、链接批注、作者、重名、BOM、GB18030、表格引号及注入、Markdown 注释、写入故障和复扫阳性阻断。无效工作簿和嵌入对象拒绝。tests/plugin.test.mjs 验证 @ 只发动作，不发送路径。真加密 Office 文件、桌面文件选择和宿主预上传仍待实测。 |
| 08 | test_forget 和 test_scope 验证遗忘后不同代号，test_wire 检查 stderr。未在 Windows 复查宿主缓存、窗口输入和实际 session/disposed 事件。 |

## Windows 补验
在测试 DSH 记录版本和解释器，选受保护路由重复两轮合成请求并检查上游，停止网关验证无直连。另测标题、压缩、子代理和附件。重启、关闭会话后比对代号及宿主缓存。通过 @Privacy 选六种合成文件和加密工作簿，检查无原件上传、输出和临时目录。@Privacy-query 在受控 CRM 上拒绝、确认、重放、换站，核对提交与日志。Windows 上复测 AIMem 两条后台路径。独立复核及真实 Windows 未完成。

## AIMem 后台总结专项与误伤边界

- ds_aimem cbd396a 的 integration/summary_host.py 在 macOS 真实 DSH 下触发后台同步，跟随和固定模型各执行一次事实总结、一次实体关系抽取。模拟上游收到 4 份请求，八类合成原值均未出现。相同号码变体一致，两位客户可区分。模拟回复入库保留 42 元事实、两个实体和一条关系。test_private_summary.py 另测直连、重试及脱敏失败不回退明文。未评估真实模型的总结质量。
- 同形压力样本中，50 个手机号均未泄漏，50 个同形订单号也全部被替换成业务代号。保留相等关系仍会失去原编号，分析前宜先筛选业务字段。此结果不能外推为真实分布的误伤率。
