# Creator Research Toolkit

Windows source edition · v1.0.0 · [简体中文](README.zh-CN.md)

[Terms](TERMS.en.md) · [Privacy Policy](PRIVACY.en.md) · [MIT License](LICENSE)

[Installation guide](INSTALL.en.md) · [User guide](USER-GUIDE.en.md)

Read and accept the terms and privacy policy in the dashboard on first use.

1. Install Python 3.10 or newer from [python.org](https://www.python.org/downloads/windows/), with the Python launcher or Python available on PATH.
2. Extract the ZIP into a writable folder. Double-click **Start.bat**. The dashboard opens at `http://127.0.0.1:8766` and works with an empty database.
3. Enable **YouTube Data API v3** in your Google Cloud project, create an API key, and restrict it to that API. Put it on one line in `api_key.txt` beside `research.py`, or set the `YOUTUBE_API_KEY` environment variable. Keep the key private. [Google setup instructions](https://developers.google.com/youtube/v3/getting-started)
4. In **Collection settings**, select categories or add keywords, save, then click **Collect now**. Reload the dashboard after collection. Use the language links at the top to switch languages.

**Videos** offers sortable columns and local filters. **History** plots saved observations. **Run log** shows search requests and detail units separately. **Export CSV** creates or replaces `report.csv`, `video_history.csv`, and `channel_history.csv` in the application folder.

`update_now.bat` collects and exports. For recurring collection, optionally register `scheduled_update.bat` in Windows Task Scheduler. The ZIP does not register a task. To run from a terminal, use `py -3 research.py dashboard --open-browser`, `py -3 research.py collect`, or `py -3 research.py export`.

The quota display estimates usage by this installation against the defaults of 100 search requests and 10,000 other units per Pacific day. Pagination and unsuccessful attempts count toward the local estimate. Account for other tools and any quota overrides in Google Cloud. [Quota rules](https://developers.google.com/youtube/data/determine_quota_cost)

Collection refreshes known videos. The dashboard and CLI purge API records and snapshots after 28 days, and remove app-managed CSVs containing expired records when writable. Apply the same deadline to copied or shared exports based on their capture timestamps. To reset the installation, stop the dashboard and collector, then remove `research.db` and any associated `research.db-wal` and `research.db-shm` files. Delete any old CSV copies separately. The dashboard binds to localhost.


Maintainer contact: creatorresearchtool@gmail.com. Do not send API keys or private data.
