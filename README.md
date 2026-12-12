# DSH Privacy Guard

面向企业客户数据的本地隐私保护插件规划。目标是在模型收到请求前尽量移除个人信息，同时允许用户授权本地工具使用必要原值完成查询。

例如，用户需要按手机号查订单。模型只接触代号，受控工具向指定 CRM 填入手机号，模型收到订单状态等必要结果。

也可以直接说「@Privacy 帮我把这个 Excel 脱敏，我要发给合作方」。计划在本地生成独立副本，说明处理范围和待检查项，不自动外发。@ 名称待宿主验证。

**当前仅有规划，尚未实施，不能作为已启用的隐私保护措施。** 等待启动通知。

- [产品简报（BRD）](openspec/changes/protect-model-inputs/product.md)
- [八类变体、误判反例与文件范围](openspec/changes/protect-model-inputs/coverage.md)
- [P0 识别范围、参考方案与限制](openspec/changes/protect-model-inputs/design.md)
- [验收场景](openspec/changes/protect-model-inputs/specs/privacy-guard/spec.md)
- [待办](openspec/changes/protect-model-inputs/tasks.md)

使用 OpenSpec 1.15.0。规划检查命令为 `openspec validate protect-model-inputs --strict`。尚无应用或运行测试命令。
