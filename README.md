\# Pulsewatch



Фоновый мониторинг сайта и каналов на Python с уведомлениями Telegram, встроенными кнопками и антиспам



\* DESCRIPTION.

This is a Python background monitor that checks HTTP and TCP targets and sends status notifications to Telegram with inline buttons, anti-spam suppression, local timestamps, and browser headers.



Supported target types and features:

\- `http` — HTTP/HTTPS checks with expected status code validation, redirect following, and optional substring matching (`contains`).

\- `tcp` — socket reachability check by `host` and `port`.

\- Browser headers (`User-Agent`, `Accept`, `Accept-Language`) and environment proxy support (`trust\_env=True` via `httpx`).

\- Telegram alerts with inline URL buttons, state persistence, and duplicate failure suppression.

\- Local timestamps in logs/alerts and headless background execution on Windows via `pythonw.exe`.



\* INSTALLATION.

1\. Clone the repository and enter the project directory:

git clone https://github.com/UmiAsa/Pulsewatch.git

cd Pulsewatch



2\. Create a virtual environment and install dependencies:

python -m venv .venv

.\\.venv\\Scripts\\Activate.ps1

pip install httpx



3\. Copy the example config and environment template:

Copy-Item .env.пример .env

Copy-Item config.example.toml config.toml



4\. Fill in Telegram credentials in `.env` and configure targets, `interval\_seconds`, and `timeout\_seconds` in `config.toml`.



\* USAGE.

Run a single check cycle in the console:

.\\.venv\\Scripts\\python.exe -m Pulsewatch.runner --once



Run continuously in the background on Windows without a console window:

Start-Process -WorkingDirectory "C:\\pulsewatch" -FilePath "C:\\pulsewatch\\.venv\\Scripts\\pythonw.exe" -ArgumentList "-m Pulsewatch.runner --log logs\\pulsewatch.log"



\* ADDITIONAL FEATURES.

\- \*\*Task Scheduler (`taskschd.msc`):\*\* Can be run automatically at logon or startup by pointing an action to `.venv\\Scripts\\pythonw.exe` with `-m Pulsewatch.runner --log logs\\pulsewatch.log` and working directory `C:\\pulsewatch`.

\- \*\*Ignored runtime artifacts (`.gitignore`):\*\* `.env`, `.venv/`, `logs/`, and `data/` are excluded from version control so secrets, logs, and local state are not committed.

