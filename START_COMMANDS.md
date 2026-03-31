# AI-Help 启动命令速查

当前版本面向个人开发期局域网使用：

- 后端直接本机执行 Python / Shell 命令
- 不再启动 Shipyard Neo
- 不再启动 Cloudflare Tunnel
- 不再启动 SuperLocalMemory
- `/chat` 默认免设备绑定

## 1. 安装依赖

```powershell
python -m pip install -r requirements.txt
```

## 2. 启动后端

```powershell
.\start-backend.ps1
```

默认地址：

```text
http://127.0.0.1:8000
```

同 WiFi 设备访问时，使用电脑的局域网 IP：

```text
http://<电脑局域网IP>:8000/chat
```

## 3. 常用检查

```powershell
Invoke-RestMethod http://127.0.0.1:8000/api/health
Invoke-WebRequest http://127.0.0.1:8000/chat
Get-NetTCPConnection -LocalPort 8000 -State Listen
```

## 4. 运行目录清理

```powershell
.\clean-runtime.ps1
```
