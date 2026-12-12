# 创作者研究工具箱

Windows 源码版 · v1.0.0 · [English](README.md)

[用户条款](TERMS.zh-CN.md) · [隐私政策](PRIVACY.zh-CN.md) · [MIT 许可证](LICENSE)

首次打开看板时，请阅读并同意用户条款和隐私政策。

安装与首次配置：[安装指南](INSTALL.zh-CN.md) · 看板与数据操作：[使用指南](USER-GUIDE.zh-CN.md)

1. 从 [python.org](https://www.python.org/downloads/windows/) 安装 Python 3.10 或更新版本，确保可使用 Python Launcher 或已把 Python 加入 PATH。
2. 将 ZIP 解压到可写目录，双击 **Start.bat**。程序会自动打开 `http://127.0.0.1:8766`，首次启动会创建空数据库。
3. 在 Google Cloud 中启用 **YouTube Data API v3**，创建 API Key 并限制它只用于此 API。把密钥写入与 `research.py` 同目录的 `api_key.txt`，仅写一行。也可通过环境变量 `YOUTUBE_API_KEY` 配置。请妥善保管密钥。[Google 配置说明](https://developers.google.com/youtube/v3/getting-started)
4. 打开 **采集设置**，勾选分类或填写关键词，保存后点击 **立即运行 API 采集**。采集后刷新页面。页首可切换中英文。

**视频分析**支持按列排序和筛选。**历史曲线**展示保存的快照。**采集记录**分别列出搜索请求数与明细用量。**导出 CSV**在程序目录生成或覆盖 `report.csv`、`video_history.csv` 和 `channel_history.csv`。

`update_now.bat` 执行采集、导出。需要定时运行时，可自行在 Windows 任务计划程序注册 `scheduled_update.bat`。终端入口为 `py -3 research.py dashboard --open-browser`、`py -3 research.py collect` 和 `py -3 research.py export`。

配额显示按美国太平洋时间自然日统计本安装发起的请求。默认上限为搜索 100 次、其他接口共 10,000 单位。分页和失败尝试都计入本地估算；实际配额及其他应用的用量请看 Google Cloud。[配额规则](https://developers.google.com/youtube/data/determine_quota_cost)

程序会刷新已知视频。看板和命令行入口会清理超过 28 天的 API 数据，并在可写时删除含过期记录的工具管理 CSV。外部副本或备份按各条记录的采集时间适用同一截止日期。需要清空数据时，先关闭看板和采集，再删除 `research.db` 及可能存在的 `research.db-wal`、`research.db-shm`，并单独删除已导出的 CSV。看板仅监听本机回环地址。


联系维护者：creatorresearchtool@gmail.com。请勿发送 API Key 或私人数据。
