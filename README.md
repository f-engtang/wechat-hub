# 微登 · WeChat Hub

Windows 端微信多账号快捷登录管家。它管理**官方微信 4.x 客户端自己的登录态**：每个账号首次扫码并开启“自动登录”后，保存一份 Windows DPAPI 加密的状态快照；之后一键恢复、一键点击官方“进入微信”，在多个账号之间切换，重启电脑也能自动恢复上次账号。

> 它不保存账号密码，不提取或注入会话 token，不修改微信程序文件，不复制聊天数据库。

> [!IMPORTANT]
> 本项目已于 2026-12-24 归档开源，不再维护。它管理的是 **PC 微信客户端自身**的登录态（需要微信在线才能给第三方网站/应用提供「微信快捷登录」），并非脱离微信的通用网站登录态方案。请先看懂「[应用/网页快捷登录说明](#应用网页快捷登录说明)」与「[已知限制](#已知限制)》再决定是否使用。

## 下载

可直接从 [Releases](https://github.com/f-engtang/wechat-hub/releases) 下载打包好的 `WeChatHub.zip`，解压后双击 `启动微登.bat`（或 `WeChatHub\WeChatHub.exe`）。整个 `WeChatHub` 文件夹需一起保留，不能只拷走 exe。

## 快速开始（源码 / 本地构建）

1. 双击项目根目录的 **`启动微登.bat`**（调用 `dist\WeChatHub\WeChatHub.exe`）。
   也可以直接运行 `dist\WeChatHub\WeChatHub.exe`；整个 `dist\WeChatHub` 文件夹要一起保留，不能只拷走 exe。
2. 首次使用点 **“添加账号”** → **“打开微信扫码”**。
3. 用手机微信扫码登录，并在手机上开启 **“自动登录该设备”**（登录后手机顶部“微信已登录”横幅里可以设置）。
4. 软件检测到登录成功后，会关闭微信、加密保存登录态，然后自动验证一次“一键登录”。验证通过后账号卡片会显示“在线”。
5. 重复“添加账号”把其他微信号也保存进来。之后在“账号管理”里点 **“一键登录”** / **“切换到该账号”** 即可。

## 功能

- **账号管理**：多账号卡片、在线/已保存/需重新授权状态、重命名、删除、重新授权。
- **一键登录 / 切换**：关闭当前微信 → 恢复目标账号的加密快照 → 启动官方微信 → 自动点击“进入微信” → 验证主窗口。
- **重启保留**：登录态保存在本机加密快照中，重启电脑后不会丢；开启“开机自动启动 + 启动后自动登录上次账号”后，开机后自动在后台恢复上次账号。
- **快捷登录**：电脑微信在线时，第三方网站/客户端调用微信登录会直接走电脑端确认，不需要再扫码。若要用另一个账号登录某个应用，先在“账号管理”里切换账号。
- **多开窗口（需扫码）**：在已有一个微信在线时，再打开一个新的微信窗口并切到扫码界面，用手机扫码登录要同时在线的另一个账号。这是官方多实例流程，额外账号需要扫码一次。
- **安全存储**：快照使用 Windows DPAPI 按当前 Windows 用户加密；换 Windows 用户或换电脑后无法解密。
- **托盘与自启**：关闭窗口可最小化到托盘；设置页可开关开机自启、启动后自动登录、关闭最小化、启动最小化。
- **运行日志**：`%LOCALAPPDATA%\WeChatHub\logs\app.log`。

## 应用/网页快捷登录说明

本工具不能修改第三方网站或客户端，也不会替你点第三方登录的“确认”按钮。它做的是让**电脑微信保持已登录**：

1. 在“账号管理”里一键登录目标账号，确认卡片显示“在线”。
2. 打开需要微信登录的网站或客户端，点“微信登录”。
3. 电脑微信会弹出确认，点确认即可，无需手机扫码。

如果第三方应用本身不支持电脑端确认，仍然只能按其原有方式扫码，本工具无法改变这一点。

## 多账号切换原理与边界

- 微信 PC 4.x 的登录窗口只保留一个“当前可自动登录账号”；在微信里点“切换账号”会清掉当前自动登录状态，需要重新扫码。
- 本工具在每次扫码成功后保存微信自己的登录缓存/全局配置目录快照（`%APPDATA%\Tencent\xwechat\login`、`All Users`、`xwechat_files\all_users\{login,config,sqlite,head_imgs}`、`whatsnew.dat`），切换时先关闭微信，再恢复目标账号快照，让微信登录窗口重新出现该账号的“进入微信”。
- **不会**触碰 `xwechat_files\wxid_*` 下的聊天数据库；每个账号的聊天数据仍由微信自己按账号目录管理。
- 恢复前会自动把当前现场备份到 `%LOCALAPPDATA%\WeChatHub\backups\live_*.snap`（保留最近 3 份），恢复失败时自动回滚。

### 已知限制

- 首次添加、微信登录态被服务端失效（改密码、长期未用、风控、版本变化等）时，仍需扫码一次；**不能保证永久免扫码**。
- 切换账号会关闭当前所有微信窗口（包括多开窗口）。
- 同时多开的新账号需要扫码一次；本工具不会为多开账号自动填充登录态。
- 只管理微信 4.x。本机检测到旧版 3.9.10.19 时只提示、不管理。
- 依赖微信 4.2.x 登录窗口的 UI 自动化结构（`mmui::LoginWindow`、`进入微信` 等）；微信大版本升级后如果界面结构变化，可能需要适配。
- 登录态快照与设备/Windows 用户绑定，不要跨电脑复制；不要在公共电脑保存登录态；不要用于批量养号、营销群发等违规场景。
- 本工具不是微信官方产品；请自行评估使用风险并遵守微信相关规则。

## 文件位置

| 内容 | 路径 |
| --- | --- |
| 独立程序 | `dist\WeChatHub\WeChatHub.exe` |
| 启动脚本 | `启动微登.bat`（独立程序）、`run.bat`（源码运行）、`run_debug.bat`（源码带控制台） |
| 账号与设置 | `%LOCALAPPDATA%\WeChatHub\store.json` |
| 加密快照 | `%LOCALAPPDATA%\WeChatHub\profiles\wxid_*.snap` |
| 恢复前备份 | `%LOCALAPPDATA%\WeChatHub\backups\live_*.snap` |
| 日志 | `%LOCALAPPDATA%\WeChatHub\logs\app.log` |
| 自检结果 | `%LOCALAPPDATA%\WeChatHub\selftest.txt` |

## 开发与测试

环境：Windows 11、Python 3.15（`D:\Python315\python.exe`）、PySide6 6.12、pywin32、Pillow（仅生成图标用）、`vendor/` 内的 uiautomation/comtypes。

```powershell
# 源码运行
D:\Python315\python.exe app.py --no-tray

# 后端与流程单元测试（10 项）
D:\Python315\python.exe -m unittest discover -s tests -v

# 界面渲染截图（假数据）
D:\Python315\python.exe tools\ui_smoke.py

# 界面流程测试（模拟引擎）
D:\Python315\python.exe tools\ui_flow_test.py

# 真实扫码窗口集成测试（打开微信后自动取消，不扫码）
D:\Python315\python.exe tools\ui_real_scan_test.py

# 独立程序自检
dist\WeChatHub\WeChatHub.exe --selftest
```

### 验证情况

已验证：

- 真实本机微信 4.2.1.9 检测、数据目录识别、旧版 3.9.10.19 提示。
- 源码版与打包版（frozen exe）的 UIA 自检、真实微信登录窗口识别（`login_qr`）、DPAPI 加解密。
- 真实微信目录上的快照捕获/恢复流程（当前为扫码界面状态，恢复后仍为扫码界面）。
- 添加账号/一键登录/取消扫码的界面流程（模拟引擎），以及真实微信扫码窗口打开 → 取消 → 清理进程的集成测试。
- 登录成功、登录态失效、昵称不一致、点击后转扫码等登录分支的单元测试。

**尚未端到端验证：两个真实账号之间的免扫码切换**。原因：测试期间只具备一个账号的登录界面，且开发探针点击“切换账号”后，微信清除了该账号的当前自动登录状态，无法在不扫码的情况下构造两个有效账号快照。首次使用“添加账号”时，软件会自动完成“扫码 → 保存快照 → 恢复快照 → 一键登录”的完整验证；如果该验证通过，说明单账号快照链路成立。添加第二个账号后，即可实测切换。如切换时出现“显示账号与记录不一致”或仍弹扫码，请把 `%LOCALAPPDATA%\WeChatHub\logs\app.log` 发给开发者适配。

## 打包命令

```powershell
# 先准备构建依赖（只需一次；本项目构建时放在 .builddeps）
# 用 Python 3.11 的 pip 安装 pyinstaller 到 .builddeps，再用 3.15 运行
$env:PYTHONPATH = "$PWD\.builddeps;$PWD\vendor"
D:\Python315\python.exe -m PyInstaller --noconfirm --clean --windowed --name WeChatHub ^
  --icon assets\icon.ico --add-data "vendor;vendor" --add-data "assets;assets" ^
  --hidden-import win32crypt --hidden-import win32timezone --hidden-import shlex ^
  --hidden-import uiautomation --hidden-import comtypes --hidden-import comtypes.client ^
  --hidden-import comtypes.stream --hidden-import comtypes.automation --hidden-import comtypes.typeinfo ^
  --collect-submodules comtypes app.py
```

> 构建时出现的 `UIAutomationClient_VC140_X64/X86.dll not found` 是 uiautomation 可选加速库的警告；系统 UIAutomation 可用，`--selftest` 已验证 `uia_ok=True`。

## 开源许可与免责声明

本项目以 **GNU General Public License v3.0** 开源，详见 [LICENSE](LICENSE)；随附第三方组件见 [NOTICE.md](NOTICE.md)。

本项目非微信官方产品，与腾讯公司无关，仅用于个人在自己电脑上简化微信账号登录操作。请自行评估风险并遵守微信软件许可及相关服务条款，**不得**用于批量养号、营销群发、自动化套利或其他违规用途。作者不对使用本软件产生的任何后果（包括但不限于账号限制、数据损失）承担责任。
