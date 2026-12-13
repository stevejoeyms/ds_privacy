# DSH Privacy Guard

帮助客服、运营和分析人员在发送给模型之前替换客户个人信息，或在本地生成分享副本。当前为开发版，已在 macOS DSH 0.2.2-rc.5 headless 配合模拟模型验证。Windows 桌面待实测。

## 使用范围

- 在 DSH 选择 **Privacy · DeepSeek（文本脱敏）** 后，该模型的 Messages 请求在本机逐轮处理，再转发至管理员配置的上游。可识别大陆手机、身份证、邮箱、银行卡、固话、普通护照、部分港澳台证件及车牌。已识别的完整值在当前作用域内使用临时代号，相同电话不代表同一客户。
- 在输入框选择 **@Privacy** 候选，在本机窗口选择一个文件。支持 XLSX、CSV、TSV、TXT、纯文本 LOG 和 Markdown。原件留在本地，副本同目录按序号另存。无需在聊天中附加原件或路径。Excel 导出数据副本，保留隐藏状态，清空公式及缓存，移除表名、样式、批注和链接。首行作为列名，文本支持 UTF-8、UTF-8 BOM 和 GB18030。单文件上限 64 MiB，工作表最多 200 万格，需要支持硬链接的文件系统。
- 选择 **@Privacy-query** 在本机输入完整号码并核对目标。仅在确认后向预设订单接口提交一次，返回允许的订单状态。仅支持固定 HTTPS JSON 接口，未接入企业 SSO 或通用浏览器页面。

**安装插件不会接管其他模型。** 普通聊天可能在本地历史保留原文。其他供应商、独立模型请求、附件上传、截图和自由文本中的姓名地址等不保证覆盖，受保护路由拒绝不支持的附件。规则可能漏检或误判。导出后请复核，插件不自动外发。不得向未经批准的模型或站点发送业务数据。

## 开发与配置

使用 Python 3.12+（含 Tk），在独立环境执行 python -m pip install -r requirements.txt。插件采用 DSH 本地 Cordis bundle，入口见 package.json 和 cordis.patch.yml。通过宿主启动环境提供配置，勿将密钥写入仓库。

| 配置 | 用途 |
| --- | --- |
| DS_PRIVACY_PYTHON | Python 解释器绝对路径 |
| DS_PRIVACY_UPSTREAM | 经批准的 DeepSeek Messages API 根地址，含所需路径前缀，勿含密钥。不设置时只启用本地窗口 |
| DS_PRIVACY_API_KEY | 与上游匹配的专用凭据，使用受管启动环境，禁止把凭据暴露给不可信子进程 |
| DS_PRIVACY_CRM | 可选的订单查询完整地址，接收 POST JSON 的 phone 字段，返回 status 为 ACTIVE、PENDING、CANCELLED、COMPLETE 或 NOT_FOUND |

开发环境执行以下检查。回放使用临时 HOME、合成数据和回环 HTTP，DSH_BIN 可指定本机命令路径。第二次回放直接加载本仓插件路由。

~~~sh
python -m unittest discover -s tests -v
npm test
python -m tests.dsh_probe --both
openspec validate protect-model-inputs --strict
openspec validate harden-privacy-review-fixes --strict
~~~

[产品简报](openspec/changes/protect-model-inputs/product.md) · [验收矩阵](openspec/changes/protect-model-inputs/coverage.md) · [设计](openspec/changes/protect-model-inputs/design.md) · [验证记录](openspec/changes/protect-model-inputs/verification.md)

## 测试与验收

[模型发送前脱敏 E2E 用例、运行命令和待验项](E2E.md)
