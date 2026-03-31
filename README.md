# AI-Help MVP

AI-Help 当前是一个个人开发期的双层智能体原型：

- 场景层：对话、路由、工作记忆、工具调用、已发布技能调用
- 平台层：任务、运行、审批、技能构建、提案和治理视图
- 执行层：开发期直接使用本机 `subprocess` 执行 Python / Shell
- 前端：纯静态 JS WebUI 和 `/chat` 聊天页
- 持久化：文件化 JSON/TOML，运行态集中在 `runtime/`

当前已移除：

- Cloudflare Tunnel
- 聊天设备绑定 / 二维码 / cookie 续期
- SuperLocalMemory 长期记忆
- Shipyard Neo HTTP 沙箱

## 运行

安装依赖：

```powershell
python -m pip install -r requirements.txt
```

启动：

```powershell
.\start-backend.ps1
```

默认监听：

```text
http://0.0.0.0:8000
```

本机访问：

```text
http://127.0.0.1:8000
```

同 WiFi 手机访问聊天页：

```text
http://<电脑局域网IP>:8000/chat
```

## 配置

- `config/app.toml`
  后端监听地址、端口和局域网聊天入口配置。
- `config/provider.toml`
  模型提供商默认配置。实际 Key 可写入 `local/config/provider.toml` 或通过 WebUI 保存。
- `config/sandbox.toml`
  当前只保留本机执行超时和 profile 标签。
- `config/memory.toml`
  长期记忆默认关闭，仍保留工作记忆和上下文压缩。
- `config/skill.toml`
  已发布技能目录和场景技能运行目录。

## 运行态目录

```text
runtime/data              # 任务、运行、会话、审批、provider 配置
runtime/workspaces        # 平台核实验工作区
runtime/tool_runs         # 基础工具执行工作区
runtime/scene_skill_runs  # 场景 skill 执行工作区
debug/                    # smoke test / 手工调试输出
```

清理运行态：

```powershell
.\clean-runtime.ps1
```

## 当前基础工具

- `weather_query`
- `web_search`
- `http_fetch`
- `file_read_text`
- `file_write_text`
- `directory_list`
- `file_stat`
- `browser_exec`

说明：

- Python / Shell 类工具现在直接在本机执行。
- `browser_exec` 暂未接入真实浏览器自动化驱动，会显式返回不可用。
- 长期记忆相关工具默认不暴露给场景路由。

## Provider 兼容

当前保留统一 provider 入口：

- `DeepSeek`
- `本地模型连接`
- `OpenAI`
- `Anthropic`
- `Google`
- `OpenAI-compatible`

如果厂商没有完成配置，运行时会直接报错，不做静默 fallback。

DeepSeek 可在 WebUI 的“模型连接配置”里填写 Key 并测试连接，也可以写入 `local/config/provider.toml`。

## 验证

常用 smoke：

```powershell
python test/smoke_backend.py
python test/management_query_smoke.py
python test/tool_protocol_smoke.py
python test/skill_boundary_smoke.py
python test/provider_config_smoke.py
```
