<h1 align="center"><img src="AutoShift48.png" width="38" alt=""> Codex AutoShift</h1>

<p align="center"><strong>在 Codex 原生聊天框里自动调节推理强度，实时查看档位和 Token 用量。</strong></p>

<p align="center">
  <a href="https://github.com/daotian1987/Codex-AutoShift/releases/download/v8.0.1/Codex-AutoShift-8.0.1-Windows-x64-Setup.exe"><img src="docs/images/download.svg" width="340" alt="下载 V8.0.1 Windows x64 安装包"></a><br>
  <strong><a href="https://github.com/daotian1987/Codex-AutoShift/releases/download/v8.0.1/Codex-AutoShift-8.0.1-Windows-x64-Setup.exe">直接下载 EXE</a></strong> · V8.0.1 · Windows 10/11 x64 · 9.09 MiB · 已内置 Python<br>
  <a href="https://github.com/daotian1987/Codex-AutoShift/releases/download/v8.0.1/SHA256SUMS.txt">SHA-256 校验文件</a>　·　<a href="https://github.com/daotian1987/Codex-AutoShift/archive/refs/tags/v8.0.1.zip">下载 V8.0.1 源码</a>　·　<a href="https://github.com/daotian1987/Codex-AutoShift/releases/tag/v8.0.1">更新说明</a><br>
  <a href="#安装与试用">安装教程</a>　·　<a href="#使用截图">使用截图</a>　·　<a href="https://github.com/daotian1987/Codex-AutoShift/releases">安装包与历史版本</a>　·　<a href="https://github.com/daotian1987/Codex-AutoShift/issues/new/choose">反馈问题</a>
</p>

> **首次使用**　请先阅读[启用前须知](#启用前请读)。这是独立实验项目，与 OpenAI 无隶属关系。请在下载时核对版本和 SHA256 校验值，Windows 安装包未签名。

## 功能介绍

| 功能 | 使用场景 |
| --- | --- |
| **自动调档** | 根据当前任务和最近的对话，在 Low、Medium、High、XHigh 之间选择。简短回复可降档，复杂排查和连续重试可升档。可用档位取决于模型。 |
| **实时悬浮窗** | 对照请求原档和服务端返回的实际档位，查看单次请求的总 Token、推理 Token 和输入缓存命中率。 |
| **直通模式** | 临时暂停调档，继续通过本机服务转发请求，保留用量显示和已有连接。 |
| **登录重连** | 复用本机固定端口和已保存的地址。可选随 Windows 登录自动重连，默认关闭。 |
| **调档策略** | 在「更多设置」选择标准、轻量优先或深入优先，限制最低和最高档位。 |
| **用量报告** | 图表对比固定 Low、固定 High 和自动调档。查看上次报告无需重新发出请求。 |

## 使用截图

<p align="center">
  <img src="docs/images/control.png" width="400" alt="V8.0.1 控制中心和请求仪表盘">
</p>

**怎么查看调档结果？** 启用后，仪表盘左侧是请求原档，右侧是服务端返回的实际档位。控制中心的「查看上次报告」可直接打开本地用量对比结果。报告使用标准策略，各组输入长度可能不同，差额不能折算成订阅额度或费用。

<p align="center">
  <img src="docs/images/monitor.png" width="326" alt="完整悬浮窗">
  <img src="docs/images/compact.png" width="326" alt="精简悬浮窗">
</p>

**悬浮窗怎么恢复？** 点折角箭头可折叠或展开，点 × 只隐藏悬浮窗。双击快捷方式，在主面板点击「显示悬浮窗」。更多设置可切换深色模式。图中悬浮窗使用演示数据，缓存命中率仅表示输入缓存占比。

## 安装与试用

1. **检查环境。** 在 Windows 10/11 x64 上打开 Codex 桌面端，用 ChatGPT 登录并确认可以正常聊天。请先备份已有的 `config.toml`。暂不支持已设置 `model_provider` 的配置，请勿同时运行多个版本。
2. **升级旧版。** 等待任务结束，在旧版选择「彻底停用并还原」，关闭控制面板后再升级。还原会断开已绑定的聊天，请先保存工作。首次安装可跳过此步。
3. **运行 V8.0.1。** 下载上方 EXE，核对 SHA-256 后双击安装，从桌面或开始菜单打开 Codex AutoShift。点击「开启自动调档」。如 Codex 未加载新配置，请完全退出再重新打开。
4. **验证首次调档。** 新建对话发送 `你回复ok`。等回复完成后，查看悬浮窗是否更新，以及「实际档位」是否显示 Low。再试一项复杂任务，例如 `分析两个线程按相反顺序加锁时的死锁风险`，观察档位变化。
5. **下次开机。** 如果没有勾选登录自动重连，请先启动 AutoShift 并确认服务已连接，再向已绑定本地路由的对话发送消息。

**没有看到档位变化？** 确认「自动调档」已启用，且悬浮窗时间随新请求更新。服务端未回传档位时无法确认实际档位。规则可能误判，早期测试尚未证明稳定节省 Token。

- 「连接测试」和「用量对比」分别发送 **2 次**和 **10 次**真实模型请求，会消耗账号额度。需要可用的 `codex.exe` 和配置顶层的 `model` 字段。
- 如需从源码运行，请完整解压源码包，安装 64 位 Python 3.11（含 Tk、pip），先双击 `setup.cmd`，再双击 `start.cmd`。
- 离线测试可运行 `.venv\Scripts\python.exe -B -m unittest check_policy check_v8`。详见 [V8 使用说明](V8使用说明.txt)。

## 启用前请读

- **本地代理会处理聊天内容、代码和授权头。** 客户端通过 HTTP 连接到 `127.0.0.1:14036`，程序再通过 HTTPS 转发给 `chatgpt.com`。直通模式也经过本地服务。请只在可信个人电脑试用，避免用于敏感项目。若服务未运行或端口被其他程序占用，请暂停发送，其他监听程序可能接收请求。
- **本机数据。** 程序会读取本机 Codex 会话文件辅助判断档位，在安装目录保存用量、档位、窗口状态和诊断日志。请勿分享整个目录。
- **配置改动。** 默认配置目录为 `%USERPROFILE%\.codex`，设置了 `CODEX_HOME` 时以该目录为准。启用时会将 `config.toml` 备份到 `config.before_local_effort.toml`，写入 `local_effort` 提供商，并按需修改用户 `NO_PROXY` 的回环地址。勾选登录重连会写入当前用户的 Windows Run 启动项。

## 暂停、还原与卸载

- **只想暂停调档**，请选择 **直通模式**，保持服务运行。
- **准备卸载**，请等待任务结束，点击 **彻底停用并还原**，关闭面板，重启 Codex，再从 Windows「已安装的应用」卸载。源码用户也可运行 `restore.cmd` 还原。
- **旧对话断开** 时，其他提供商、旧端口或已丢失的地址可能无法自动恢复。彻底停用后，已绑定本地服务的对话可能需要新建会话。若还原失败，请保留程序和备份，核对配置文件及 `NO_PROXY`，避免覆盖自己的后续修改。

## 反馈问题

[提交使用反馈与故障报告](https://github.com/daotian1987/Codex-AutoShift/issues/new/choose) · [查看已有问题](https://github.com/daotian1987/Codex-AutoShift/issues)

欢迎反馈调档误判、重连失败，以及完成同类任务所需的时间和重试次数。请使用虚构任务复现，隐去个人信息，勿上传真实聊天、代码、原始日志、配置、登录信息或完整本地地址。
