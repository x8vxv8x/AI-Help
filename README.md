# AI-Help MVP

一个保持精简的自主迭代平台原型。当前版本已经切成 `Python backend + JS WebUI`:

- Python 后端负责任务、运行、编排、沙箱和日志流
- JS WebUI 负责可视化操作和运行状态展示
- 文件化持久化保证实现轻量、易理解、易迁移
- 已支持“情报事件 -> 转任务”的最小链路

## 运行

```powershell
.\start-backend.ps1
```

默认地址:

```text
http://127.0.0.1:8000
```

## 当前能力

- `POST /api/tasks`
  创建一个实验任务
- `POST /api/runs`
  运行一次精简流程:
  `discovery -> evaluation -> sandbox_probe -> implementation -> verification -> decision`
- `GET /api/dashboard`
  读取 WebUI 所需的聚合数据

## Provider 兼容

当前已经预留这几类提供商的统一入口:

- `DeepSeek`
- `本地模型连接`
- `OpenAI`
- `Anthropic`
- `Google`
- `OpenAI-compatible`

如果厂商没有完成配置，运行时会直接报错，不会再自动回退。

DeepSeek 现在推荐直接在 WebUI 的“模型连接配置”里选择厂商、填写 Key，然后点击“测试连接”。

如果你更想用环境变量，也可以设置:

```powershell
$env:DEEPSEEK_API_KEY="你的 key"
$env:DEEPSEEK_MODEL="deepseek-chat"
```

默认会使用:

```text
https://api.deepseek.com/chat/completions
```

## WebUI 已接入的实际操作

- 选择模型厂商、填写 API Key、保存本地连接配置
- 测试厂商接口是否可访问
- 创建任务
- 录入情报事件
- 将情报事件一键转成任务
- 触发运行
- 查看最近运行
- 查看每次运行的阶段输出
- 实时查看 Python 后端推送的日志

## 自主迭代在这个版本里的含义

现在它是一个受限闭环:

1. 录入一个技术追踪或实验任务
2. 让不同角色的 Agent 产出阶段性结论
3. 在独立 workspace 内生成实验产物
4. 执行最小验证
5. 输出 `needs_human_review` 或 `archive`

它不是完全自治系统，但已经把最关键的边界留出来了。
