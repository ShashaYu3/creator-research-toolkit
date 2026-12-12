# Creator Research Toolkit Privacy Policy

Creator Research Toolkit runs locally and uses YouTube API Services. It sends your provided API key, search terms, selected filters, and identifiers of videos or channels being refreshed to Google's YouTube Data API over HTTPS. Google processes the requests subject to the [Google Privacy Policy](https://policies.google.com/privacy). Video links open YouTube in your browser.

The toolkit uses public video and channel metadata, raw public statistics, source keywords and UTC capture times to display and export research results. It does not use OAuth, request YouTube account passwords, upload files, run analytics telemetry, or transmit records to the project maintainer. It does not embed third-party ads or video players. Keep your credentials and local files private.

The toolkit reads your API key from a local file or environment variable. It stores query settings, a local policy acceptance marker, data, quota counts, and collection logs on your computer. The localhost cookie crt_lang remembers the interface language.

API metadata and statistics expire 28 days after capture or the latest successful refresh of the current record. Historical snapshots use their original capture times. Cleanup runs when you start the dashboard or run a collection or export, and every five minutes while the dashboard is open. App-managed CSVs with expired or legacy data are removed when writable. Close Excel or another app holding a file open so cleanup can retry. The toolkit cannot delete copied, shared, or backed-up exports, and it cannot run cleanup while the computer is off or the tool is stopped. Remove exported copies before their records reach 28 days.

To delete local data, stop the dashboard and collector and remove the local database and its -wal and -shm files, CSVs, and any external copies. Remove the configuration, API key, consent file, and logs as well if you want to remove local settings. This does not delete anything from YouTube. To stop requests, stop scheduled collection and remove or revoke the API key in Google Cloud. For privacy questions, email creatorresearchtool@gmail.com. Do not include credentials or private data.
