# 模型发送前脱敏 E2E

在仓库根目录使用 Python 3.12+（实测 3.13）和已安装的 DSH CLI。安装 requirements.txt 中的依赖。脚本默认使用 macOS 的 DeepSeek Harness.app。其他安装位置请把环境变量 `DSH_BIN` 设为可执行 CLI 的绝对路径。

```sh
python -m tests.dsh_probe --both
```

脚本使用临时 DSH 目录、回环服务、合成样本和模拟模型，无需真实客户数据或密钥。请允许本机回环连接，保持 Python 断言开启。以整个命令退出码为准，只有 0 表示通过。

## 验收步骤

1. 依次走显式网关和插件注册的模型路由。后者把默认上游指向不可用地址，模拟接收端校验专用凭据。
2. 首轮输入含八类合成信息，第二轮带入历史和模拟 MCP 查询结果。每条路由都应收到两份请求，原值均不出现，八类代号齐全，历史一致，业务状态 `status=ACTIVE` 保留。
3. 两次输出以 `receiver OK` 结束。另跑 `python -m unittest discover -s tests` 可检查文件副本、授权查询、失败与重试。

## 验证边界

已在 macOS、DSH 0.2.2-rc.5 headless 环境通过。Windows 上验证桌面选文件流程、授权查询与取消。标题、上下文压缩、子代理和其他模型路由需分别核实，不能从这两条链路推断全局覆盖。
