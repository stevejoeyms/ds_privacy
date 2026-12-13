# DSH Privacy Guard（隐私脱敏助手）

帮助客服、运营和分析人员在**把数据发给大模型之前自动替换敏感信息**，或在本地生成脱敏后的文件副本，降低客户隐私外泄风险。

**分享客户表前**，用 @Privacy 生成副本并核对姓名、地址、订单号和自由文本。这些内容可能原样保留。普通模型不会因安装插件自动获得保护。

## 三种使用方式

1. **对话自动脱敏（模型：`Privacy · DeepSeek（文本脱敏）`）**
   - 在 DSH 中切换到该模型后，发送给模型的文本会在本机先做一轮脱敏替换，再转发到管理员配置的上游接口。
   - 支持识别：大陆手机号、身份证号、邮箱、银行卡号、固话、普通护照、部分港澳台证件及车牌号（同一轮作用域内使用临时代号）。
2. **本地文件脱敏（指令：`@Privacy`）**
   - 在输入框选择 `@Privacy` 后通过本机弹窗选取文件，**原件不上传、留在本地**，同目录自动生成脱敏副本。
   - 支持格式：`XLSX`、`CSV`、`TSV`、`TXT`、`LOG`、`Markdown`（单文件上限 64 MiB，表格最多 200 万格；Excel 导出为纯数据副本并清理公式/批注/外部链接）。
3. **受控订单查询（指令：`@Privacy-query`）**
   - 在本机输入完整号码并二次核对目标后，向预设的 HTTPS JSON 订单接口发起单次查询，仅返回允许的状态字段。

> ⚠️ **注意**：安装本插件**不会**接管 DSH 里的其他普通模型；自动规则无法保证 100% 覆盖截图、附件或自由文本中的姓名/地址，导出后请人工复核。

---

<details><summary>管理员配置与测试</summary>


- **环境要求**：Python 3.12+（含 Tk），在独立虚拟环境中安装依赖：
  ```bash
  python -m pip install -r requirements.txt
  ```
- **环境变量配置**（由宿主启动环境注入，切勿把密钥写入仓库）：

| 变量名 | 说明 |
| --- | --- |
| `DS_PRIVACY_PYTHON` | Python 解释器绝对路径 |
| `DS_PRIVACY_UPSTREAM` | 经批准的 DeepSeek Messages API 根地址（不设时仅启用本地窗口脱敏） |
| `DS_PRIVACY_API_KEY` | 与上游匹配的专用 API Key |
| `DS_PRIVACY_CRM` | 可选，订单查询接口地址（接收 `POST JSON { "phone": ... }`） |

### 本地测试与校验

```bash
python -m unittest discover -s tests -v
npm test
python -m tests.dsh_probe --both
openspec validate protect-model-inputs --strict
openspec validate harden-privacy-review-fixes --strict
```

---

</details>

## 相关文档

- [产品简报](openspec/changes/protect-model-inputs/product.md) · [验收矩阵](openspec/changes/protect-model-inputs/coverage.md) · [设计文档](openspec/changes/protect-model-inputs/design.md) · [验证记录](openspec/changes/protect-model-inputs/verification.md)
- [模型发送前脱敏 E2E 用例与待验项](E2E.md)
