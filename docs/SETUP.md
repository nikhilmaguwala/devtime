# Set up DevTime on a computer

No coding needed. Allow about 10 minutes per computer.

- Dashboard (CodeClock): <https://codeclock.runs-on.dev/>, hosted on Vercel.
- Server: `https://devtime-api-rxc1.onrender.com` (the setup tool already knows it).

## Before you start

1. Install **Python** from <https://www.python.org/downloads/>. On Windows, tick **Add Python to PATH**.
2. Get editor tracking:
   - Editors (VS Code, Cursor, JetBrains and others): install the **WakaTime** plugin from <https://wakatime.com/plugins>.
   - Mac apps outside editors: install the **WakaTime** Mac app.
   - If the plugin asks for a key, paste your WakaTime key. If you do not use WakaTime, skip this. The setup tool fills it in.
3. Get the DevTime files: sign in to GitHub, open <https://github.com/nikhilmaguwala/devtime>, press **Code > Download ZIP**, and unzip it.

## Set up

1. Open the dashboard and sign in.
2. Go to **Setup**, press **New key**, then **Copy key**. Make one key per computer.
3. Open the `collector` folder from the ZIP.
4. Double-click:
   - Mac: **Setup DevTime.command**. If macOS blocks it, open **System Settings > Privacy & Security** and press **Open Anyway**.
   - Windows: **Setup DevTime.bat**. If Windows warns you, press **More info > Run anyway**.
5. Paste the key and press Enter. Nothing appears while you paste. That is normal.
6. Wait for **Done**. Restart your editor and the WakaTime app.

The tool does three things:

- Sends editor time to DevTime. If you already use WakaTime, it keeps receiving your time too.
- Uploads your Claude Code token history from this computer.
- Uploads new token usage every hour.

## Bring in old work

| Work | How |
| --- | --- |
| Time already recorded by WakaTime (all computers) | Dashboard > **Import** > paste the key from <https://wakatime.com/settings/api-key> > **Start import**. Do this once, not per computer. |
| Claude Code token usage on a computer | Done by the setup tool. Only history still stored on that computer can be uploaded. |
| Coding time missing from WakaTime, if you used Claude Code | In the `collector` folder, run `python3 backfill_claude.py --since YYYY-MM-DD --dry-run`. Remove `--dry-run` to send. This is the one step that needs a terminal. |
| Other work that no tracker recorded | Cannot be recovered. |

Importing again is safe. Nothing is counted twice. After an import, check that the dashboard shows your recent days. WakaTime may hand back an older export.

## Check that it works

1. Edit and save a file, then wait 5 minutes.
2. Dashboard > **Setup**: the new key shows **used** with a recent time.
3. The first load can take a minute while the server wakes up.

## Problems

| Symptom | Fix |
| --- | --- |
| "The server rejected this key" | Create a new key and run the setup again. |
| "Cannot reach" the server | Wait a minute and run the setup again. |
| Mac: certificate error | In **Applications > Python**, double-click **Install Certificates.command**. |
| Key still shows "never used" | Restart the editor. Check that the WakaTime plugin is installed. |
| You moved or deleted the ZIP folder | Nothing to do. The hourly upload uses its own copy. |

## Check the database (optional)

1. Sign in at <https://console.neon.tech> and open the DevTime project.
2. Open **SQL Editor**.
3. Paste the contents of [db-check.sql](db-check.sql) and press **Run**. It only reads.

## Undo

1. In your home folder, replace `.wakatime.cfg` with `.wakatime.cfg.before-devtime`, if that file exists.
2. Mac: delete `~/Library/LaunchAgents/com.devtime.ai.plist` and restart. Windows: delete **DevTime AI usage** in Task Scheduler.
3. Delete the `.devtime` folder in your home folder.
