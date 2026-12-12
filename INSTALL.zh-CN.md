# 创作者研究工具箱｜安装指南

Windows 源码版 v1.0.0 · Creator Research Toolkit

本工具在自己的电脑上运行，通过 YouTube 官方 Data API 获取公开视频及频道数据。无需购买软件订阅，无需登录 YouTube 账号或授权频道管理权限。需要网络、Python 和自己的 API Key。

## 1. 准备环境

- Windows 电脑，可写入的本地文件夹，现代浏览器。
- [Python 3.10 或更新版本](https://www.python.org/downloads/windows/)。安装时启用 Python Launcher 或 Add Python to PATH。
- 在命令提示符执行 `py -3 --version`；若没有 Launcher，试 `python --version`。确认版本至少为 3.10。

不需要安装第三方 Python 库、数据库服务器或 Docker。

## 2. 下载与启动

从产品发布页下载源码 ZIP（正式发布链接待确认），解压到独立可写目录，例如 `C:\CreatorResearchToolkit`。不要直接在压缩包内运行。

双击 `Start.bat`，浏览器将打开 http://127.0.0.1:8766 。首次启动自动建立空数据库。通过页首语言入口切换简体中文或英文。运行期间保留命令窗口；关闭时按 Ctrl+C。

首次打开看板后，请阅读并同意[用户条款](TERMS.zh-CN.md)和[隐私政策](PRIVACY.zh-CN.md)。命令行采集与导出也使用这份本机同意记录。

## 3. 获取 YouTube API Key

1. 打开 [Google Cloud Console](https://console.cloud.google.com/)，登录并创建或选择项目。
2. 在 API 和服务的库中搜索 **YouTube Data API v3**，点击启用。
3. 在凭据页面选择创建凭据 → API 密钥。
4. 编辑密钥的 API 限制，选择仅允许 YouTube Data API v3；保存。
5. 在工具目录找到 `api_key.txt`，用记事本打开，只粘贴密钥一行并保存。也可设置环境变量 `YOUTUBE_API_KEY`，其优先级更高。

不要将密钥放入截图、公开视频、GitHub 或共享文件。若泄露，应在 Google Cloud 撤销或轮换。官方参考：[API 入门](https://developers.google.com/youtube/v3/getting-started)。控制台界面可能随版本调整。

## 4. 第一次采集

进入采集设置，输入关键词（每行一个），例如 AI工具、AI自动化；选择地区 TW、相关语言 zh、最近30天。可取消默认类别，避免混入不相关的类别搜索。每来源最多结果设为25，单次最多搜索请求设为4。保存配置，再点击立即运行 API 采集。

等待采集结束，刷新视频分析页面，检查采集记录是否有错误。首次结果数量取决于搜索返回、去重及额度，并非固定数量。

## 5. 可选：定时采集

打开 Windows 任务计划程序，创建基本任务，选择每天及所需时间，操作选择启动程序，浏览到工具目录的 `scheduled_update.bat`，完成后手动运行一次检查 `scheduled_update.log`。脚本先采集，成功后导出 CSV。电脑需开机、可联网，任务账户需能读取密钥和运行 Python。不要同时启动多个采集进程；可在任务设置中选择已有实例运行时不启动新实例。工具不会自动注册任务。

## 6. 常见问题

| 现象 | 处理方式 |
| --- | --- |
| Python 未找到 | 检查版本及 PATH，重新打开终端 |
| 页面无法打开 | 确认启动窗口未关闭，访问本机 8766 端口；检查端口是否被占用 |
| API 拒绝请求 | 检查项目是否启用 API、密钥是否有效及限制是否正确 |
| 额度耗尽 | 在 Google Cloud 检查实际额度，等待重置或降低采集规模 |
| 没有结果 | 检查关键词、地区、日期及采集记录；适当扩大范围 |
| BAT 被安全软件拦截 | 不关闭系统保护；审阅源码后在可信终端运行下列命令 |

在工具目录运行：

```bat
py -3 research.py dashboard --open-browser
py -3 research.py collect
py -3 research.py export
```

没有 Launcher 时可使用已验证版本的 `python` 替代 `py -3`。

## 7. 数据管理与升级

关闭看板和采集程序后再备份 `research.db`、配置及必要的数据库附属文件。密钥单独安全保管。升级时先解压到新目录并保留旧版备份，不直接覆盖正在运行的程序。清空数据时，停止程序后删除数据库及其 WAL/SHM 附属文件（如存在），并删除已导出的 CSV 及相关备份；此操作不可恢复。

看板和命令行入口会自动清理超过 28 天的 API 数据及含过期记录的工具管理 CSV。请按各记录的采集时间删除外部 CSV 副本和备份，并遵守 [YouTube API 服务条款及开发者政策](https://developers.google.com/youtube/terms/developer-policies)，按适用要求刷新或删除数据。不要把本地保存理解为永久保存许可。

下一步：[使用指南](USER-GUIDE.zh-CN.md)。
