# Creator Research Toolkit user guide

- In Collection settings choose keywords, categories, region, relevance language, and a publication window. The publication window and the 28-day storage limit operate independently. API searches return a sample of public videos.
- In Videos, click a column heading to sort. Filter by text, source, minimum raw views, maximum subscribers, or channel creation recency. Missing public statistics remain blank. In History, compare raw view counts at their stated UTC capture times. The horizontal axis uses recorded order.
- Run log shows local search-request and detail-unit counts. Compare actual account usage in Google Cloud, especially if another tool shares the project.
- Export CSV writes report.csv, video_history.csv, and channel_history.csv beside the application. Each API record has a UTC capture timestamp. Remove copies and backups before any record reaches 28 days, and avoid public redistribution. The application cleans its own CSVs when they are writable.
- To remove local data, stop collection and the dashboard, then delete the database, its WAL and SHM files, and the CSVs. Also delete any independent copies. See the [Privacy Policy](PRIVACY.en.md) and [Terms](TERMS.en.md).
