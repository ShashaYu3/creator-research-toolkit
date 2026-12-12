# Creator Research Toolkit installation guide

1. Install Python 3.10 or newer from [python.org](https://www.python.org/downloads/windows/). Enable the Python Launcher or put Python on PATH.
2. Extract the source ZIP into a writable folder and double-click Start.bat. The dashboard opens at http://127.0.0.1:8766. Read and accept the [Terms](TERMS.en.md) and [Privacy Policy](PRIVACY.en.md).
3. Enable YouTube Data API v3 in your own Google Cloud project and create a key restricted to that API. Put it on one line in api_key.txt, or set YOUTUBE_API_KEY. Keep the key private. [Google setup guide](https://developers.google.com/youtube/v3/getting-started)
4. Save your keywords or categories in Collection settings, then click Collect now. Reload when collection is complete.

Existing command-line and BAT entry points remain available. Use scheduled_update.bat in Windows Task Scheduler if desired, after accepting the terms and policy in the dashboard. Start with [the user guide](USER-GUIDE.en.md) for filtering, exports, and data deletion.
