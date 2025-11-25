# webshare — 屏幕共享 (轻量演示)

这是一个小型的屏幕共享示例项目，使用 Flask + Flask-SocketIO 做信令，浏览器端使用 WebRTC 的 getDisplayMedia 捕获屏幕并通过点对点 (P2P) 连接把媒体发送给观众。

主要改动与功能
- WebRTC 信令：将原来的通过 base64/MediaRecorder 发视频的实现替换为 WebRTC（媒体走 UDP-like，信令走 Socket.IO）。
- 信令服务器（`app.py`）：实现了演示者注册、观众加入、并转发 `offer` / `answer` / `ice-candidate` 消息。
- 演示者端（`templates/presenter.html`）：
	- 使用 `navigator.mediaDevices.getDisplayMedia()` 捕获屏幕/窗口/标签页。
	- 为每个观众创建一个 `RTCPeerConnection`（mesh 模式），并通过信令交换 SDP/ICE。
	- 提供分辨率（4K/1080p/720p/480p）和帧率选择控件。
	- 支持“切换共享屏幕”功能（在不关闭页面的情况下重新选择要共享的屏幕/窗口/标签）。
	- 支持“自动捕捉”选项：当屏幕捕获意外结束时自动尝试重新捕捉（有限重试与指数退避）。
- 观众端（`templates/viewer.html`）：
	- 使用 WebRTC 接收并播放来自演示者的媒体流。

注意：媒体通过 WebRTC 传输（浏览器会使用 UDP 或 QUIC），浏览器出于安全原因不会允许页面直接打开裸 UDP sockets。

适用场景与限制
- Mesh 模式适合小规模观众（几人到十几人）。随着观众数增加，演示者的上行带宽和 CPU 消耗会按观众数线性增长。
- 生产环境或大量观众请用 SFU（mediasoup / Janus / Jitsi / Jitsi Videobridge）或云转发服务。

快速开始（本地开发）

1. 克隆并进入仓库（假设你已在仓库目录）

2. 创建并激活虚拟环境（macOS / zsh）：
## webshare — 屏幕共享（轻量级演示/教学）

一个基于 Flask + Flask-SocketIO 的信令服务与浏览器端 WebRTC 示例，演示如何把浏览器的屏幕/窗口/标签页通过 WebRTC 发送给观众（媒体走 WebRTC，信令走 Socket.IO）。

该项目面向局域网或小规模演示场景，已实现演示者端（presenter）与观众端（viewer）的基本功能，并提供若干便捷的控制（分辨率/帧率切换、切换共享源、自动重连等）。

## 主要功能

- 演示者（presenter）页面：
  - 使用 navigator.mediaDevices.getDisplayMedia 捕获屏幕/窗口/标签页。
  - 为每个观众创建单独的 RTCPeerConnection（mesh），并通过服务器转发 SDP/ICE。
  - 分辨率与帧率选择（尝试使用 applyConstraints 动态调整；不支持时回退）。
  - 切换共享源（在页面内重新选择并替换发送轨道）。
  - 自动捕捉（当捕获被意外停止时尝试重新捕获，有限重试与指数退避，受浏览器用户交互限制）。
  - UDP 优先（在局域网可选择优先使用本地/host UDP candidate）。

- 观众（viewer）页面：
  - 接收并播放来自演示者的媒体流。
  - 支持跨浏览器的全屏切换控制。

## 技术栈

- 后端：Python, Flask, Flask-SocketIO（用于信令转发）
- 前端：HTML5 + 原生 JavaScript（WebRTC API：RTCPeerConnection, getDisplayMedia）
- 传输：WebRTC（媒体通过 UDP/QUIC/DTLS/SRTP，由浏览器底层决定），信令走 Socket.IO（WebSocket/长轮询）

## 快速开始（本地开发）

1. 克隆仓库并切到项目目录

2. 建议使用虚拟环境并安装依赖（macOS / zsh）：

```bash
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

如果在 Python 3.12+ 上遇到缺少 distutils 的问题，请先升级 pip / setuptools：

```bash
python -m pip install --upgrade pip setuptools wheel
```

3. 启动开发服务器（默认 0.0.0.0:5000）：

```bash
# 可通过环境变量调整
HOST=0.0.0.0 PORT=5000 DEBUG=True python app.py
```

可选：使用 eventlet 提升并发（需先安装）：

```bash
pip install eventlet
export ASYNC_MODE=eventlet
python app.py
```

4. 打开浏览器：

- 演示者： http://localhost:5000
- 观众： http://localhost:5000/viewer

在演示者页面点击“开始共享”，并选择屏幕/窗口/标签页。

## 配置说明（环境变量）

- `HOST` / `PORT`：服务器监听地址与端口（默认 0.0.0.0:5000）
- `DEBUG`：是否启用 Flask debug 模式
- `ASYNC_MODE`：Flask-SocketIO 使用的异步模式（例如 `eventlet` 或 `gevent`）
- `ICE_SERVERS`：JSON 字符串，前端从 `/config` 读取服务器提供的 ICE servers 列表。例如：

```bash
export ICE_SERVERS='[{"urls":["stun:stun.l.google.com:19302"]}]'
```

将 `ICE_SERVERS` 设为空数组 `[]` 可在纯局域网优先使用本地 host candidate（UDP 优先）；但复杂 NAT 场景仍需 TURN。

## 使用说明（要点）

- 分辨率/帧率：演示者页面提供选择控件，会尝试对当前 video track 使用 `applyConstraints()`。若受限或不支持，页面会提示并可重新选择共享源。
- 切换共享屏幕：在演示者页面点击“切换共享屏幕”会触发一次新的 `getDisplayMedia()`，并用新轨道替换已发送的 track（观众画面自动切换）。
- 自动捕捉：勾选后当捕获被停止会自动尝试重新捕捉，但浏览器会要求用户确认选择（不可静默恢复）。
- UDP 优先：在局域网内可启用“UDP 优先/仅 UDP”模式，客户端/服务端会优先/仅转发 UDP host candidate，降低延迟；请在受控 LAN 环境下测试并根据需要启用 TURN。
- 观众全屏：观众页面提供跨浏览器的全屏按钮；若出现无法进入全屏，请查看浏览器控制台错误并确认页面具有用户交互触发（浏览器策略限制）。

## 关于 WebRTC 与 UDP

WebRTC 媒体层通常在浏览器与浏览器之间使用 UDP-based transports（SRTP/DTLS over UDP），但是否使用裸 UDP 取决于网络/ICE 协商（host / srflx / relay）。为了在受限网络下确保连通性，通常需要配置 TURN（relay）。本项目通过信令让浏览器协商连接并使用浏览器可用的最佳路径。

## 故障排查要点

- 打不开媒体捕获：检查浏览器权限和是否有其他应用占用屏幕捕获。
- 无法建立 P2P：查看浏览器控制台 SDP/ICE 日志；查看服务器终端日志（是否正确转发 offer/answer/ice）。
- 出现 ssl.wrap_socket 相关错误：确认没有第三方包覆盖标准库 `ssl`，并确认 Python 是在有 OpenSSL 的环境下构建。

## 开发与测试

- 建议在局域网环境测试 UDP 优先特性。对于大规模观众，考虑引入 SFU（mediasoup / Janus / Jitsi）。
- 我已经为 `/health` 与 `/config` 添加了简单测试，你可以用 pytest 运行现有测试：

```bash
pip install -r requirements.txt
pytest -q
```

## 下一步建议（可选）

- 将 TURN 配置样例写入 README 并在启动时从环境读取（我可以为你实现）。
- 将 `setuptools>=65.5.0` 固定写入 `requirements.txt` 以避免 Python 3.12+ 的 distutils 缺失问题。
- 在生产环境中替换 Mesh 为 SFU 并提供部署示例。

## 贡献与许可

欢迎提交 issues 与 PR。当前仓库为演示性质，按 MIT/请见仓库 LICENSE（如无许可证请告知希望采用的许可）。

---

如果你希望我把 README 中的某一节改成更详细的操作步骤（例如 TURN 搭建示例、systemd 启动脚本、或 Dockerfile），告诉我需要补充的部分，我会接着实现并提交修改。
