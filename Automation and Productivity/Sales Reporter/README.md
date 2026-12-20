# Daily Sales Reporter

**Know yesterday's sales before you open the shop.** Daily Sales Reporter is a Windows app that reads the sales spreadsheet a shop already keeps and emails the owner a clear summary every morning: revenue, best sellers, and what needs restocking.

**[Website](https://g-ouma.github.io/Specialization/)** · **[Download for Windows](https://github.com/G-Ouma/Specialization/releases/latest/download/SalesReporter-Setup.exe)** · 14-day free trial

![Daily Sales Reporter dashboard](screenshots/dashboard-charts-light.png)

## The problem it solves

Many small shops and distributors record sales in Excel or a CSV export from their till. The owner then has to open the file, add up the day's takings, work out what sold best and check stock levels by eye. That takes time every day, and it's easy to miss an item until a customer asks for it and it has run out. Owners who aren't in the shop every day often have no quick view of how it's doing.

Daily Sales Reporter does that work automatically:

- It **adds up the figures** for any day, week or month: total revenue, number of transactions and the top-selling items.
- It **flags low stock**, listing every item below its restock level with the most urgent first.
- It **emails the report** to the owner and anyone else they choose, every day at a set time, with no button to press.
- It **emails your to-do list** too, so the morning email doubles as a reminder of what needs doing today.
- It **keeps a history** of every report and can save any of them as a PDF for records or the accountant.

## Who it's for

Small retailers, mini-markets, wholesalers and distributors, especially in Kenya and East Africa, who:

- already record sales in Excel or CSV (or can export them from a till), and
- want a daily summary in their inbox without paying for a full point-of-sale or accounting system.

It suits owners who manage a shop remotely, managers who report to an owner, and anyone who wants restocking alerts without checking the sheet by hand.

## Features

| | |
|---|---|
| **Daily emailed report** | Pick a time, and the report goes out every day while the app runs in the system tray. If the PC was off at that time, it sends as soon as the app is running again. Failed sends retry every 30 minutes, up to 3 times a day. |
| **Dashboard and charts** | Revenue, transactions and the best seller for All data, Today, Yesterday, This week, This month or a custom range. Includes a revenue-by-day (or by-month) chart and the top 5 items. |
| **Morning to-do list** | Jot down tasks on the To-do List page. Each morning's email can carry the sales report, the open tasks, or both (in one email or two). |
| **Low-stock table** | Items below their restock level, most urgent first. Out-of-stock items stand out. |
| **Works with your existing file** | Excel `.xlsx` or CSV. A setup wizard matches your column names for you, so there's no need to change how you record sales. |
| **Report History and PDF export** | Every report, sent or failed, with the reason for any failure. Open any report as it was emailed, or export it as an A4 PDF. |
| **Friendly by design** | First-run setup wizard, plain-language error messages, Light and Dark themes, and a sidebar that collapses to icons. |
| **Private** | Everything runs on your computer. Your email password is kept in Windows Credential Manager, never in a file. |
| **Free trial, then a licence** | 14 days free. After that, a licence key keeps reports sending. It's checked offline, so no internet is needed. |

## Install

1. Download [SalesReporter-Setup.exe](https://github.com/G-Ouma/Specialization/releases/latest/download/SalesReporter-Setup.exe) from the latest [release](https://github.com/G-Ouma/Specialization/releases/latest).
2. Run it. It installs for your Windows user without needing an administrator. If Windows shows "Windows protected your PC", click **More info**, then **Run anyway** (the installer isn't code-signed yet).
3. Accept the licence agreement, and leave **Start in the system tray when I sign in** ticked if you want the daily report to send automatically.
4. Open **Daily Sales Reporter** from the Start menu.

Needs Windows 10 or 11 (64-bit). Uninstalling keeps your settings and history, so reinstalling or upgrading never loses your setup.

## First-time setup

The setup wizard opens on first launch and takes about ten minutes:

![Setup wizard](screenshots/setup-wizard-light.png)

1. **Business**: your business name and currency (KES, USD, EUR, GBP, TZS, UGX or ZAR).
2. **Sales file**: choose your Excel or CSV file. The wizard matches its columns to the fields the report needs, and you pick any it couldn't match.
3. **Email**: the address to send from, who receives the report, and an App Password.
4. **Morning email**: switch on the automatic daily email, choose what to send (Sales report, To-do list or Both), and pick a time. The wizard warns you if your sales file has no date column.

**Gmail App Password:** Gmail won't accept your normal password from an app. The Help page, the setup wizard and the **Step-by-step guide** link on Email Settings walk you through it:

1. Sign in to the Gmail account the reports will be sent from.
2. Turn on **2-Step Verification** at [myaccount.google.com/security](https://myaccount.google.com/security). App Passwords only appear once it's on.
3. Open [myaccount.google.com/apppasswords](https://myaccount.google.com/apppasswords), type a name such as *Sales Reporter* and click **Create**.
4. Copy the 16-letter password Google shows, paste it into **App Password** on Email Settings, save, then click **Test Connection**.

Changing your Google password cancels App Passwords, so create a new one afterwards. Work or school accounts may have them blocked by an administrator. Other email providers work too if they offer SMTP (STARTTLS or SSL).

You can change the morning email later on the **Email Settings** page: tick **Send a morning email automatically every day**, choose what to **Send** (Sales report, To-do list or Both, and if Both, one email or two), pick a time and save:

![Daily report settings](screenshots/email-schedule-light.png)

## Everyday use

- **Dashboard**: pick a period and see the figures, charts and low-stock table. **Send Report Now** emails the period on screen. **Export PDF** saves it.
- **System tray**: with the daily report on, closing the window keeps the app running in the tray. Click the icon to open it, or right-click it for **Send Report Now** and **Quit**. Opening the app again from the Start menu brings up the running copy, so reports are never sent twice.
- **To-do List**: add tasks, tick them off as you go, and **Clear Completed** when you like. Open tasks go out with the morning email if you chose To-do list or Both. **Email To-do List Now** sends them straight away. If the list is empty, no to-do email is sent.
- **Report History**: every report, newest first. Filter by Sent or Failed, hover over a failure to see why, and double-click to see the email as it was sent.
- **Licence**: shows the trial days left. To buy, call or WhatsApp +254 111 577 163 or email geraldeouma@gmail.com, pay, and you'll receive a key (starting `SR1-`). Paste it here and click **Activate**.
- **Help**: the app's version and licence, how to get support (phone or WhatsApp +254 111 577 163, or geraldeouma@gmail.com), a quick-start list, and buttons that open the log and data folders.

What the emailed report looks like:

![The report email](screenshots/gmail%20shot.png)

## Your sales file

A `.csv` file or an Excel `.xlsx` workbook (first sheet, headings in the first row). Column names can be anything: the app matches them to these fields:

| Field | What it is |
|---|---|
| Transaction ID | Transaction identifier |
| Item name | Product name |
| Quantity sold | Quantity sold |
| Price | Selling price per unit |
| Stock on hand | Latest recorded stock level |
| Restock level | Minimum stock before the item counts as low |
| Sale date (optional) | Such as `17/12/2026` or `2026-12-17`. Needed for Today, Yesterday, This week and the other periods. |

Example:

```csv
transaction_id,item_name,quantity_sold,price,stock_on_hand,restock_level,date
T001,Unga,3,180,12,10,2026-12-01
T002,Milk,2,70,8,10,2026-12-01
T003,Bread,4,65,15,8,2026-12-03
```

Keep product names consistent across rows. Quantities for the same product are added together, and the stock check uses the latest stock and restock values recorded for each product (up to the end of the chosen period). Excel date cells work as they are. Save old `.xls` files as `.xlsx` first. The bundled `data/sales.csv` sample gives KES 5,045.00 revenue from 12 transactions, with Unga the best seller and Milk, Sugar and Cooking Oil to restock.

## Your data and privacy

Settings, report history and the log live in your Windows user's app-data folder, `C:\Users\<you>\AppData\Local\SalesReporter`. The **Open Data Folder** link on Business Settings, or the button on the Help page, opens it. Copy that folder to back everything up.

- `config.json`: your settings (no passwords).
- `report_history.db`: every report (SQLite).
- `todos.db`: your to-do list (SQLite).
- `logs\sales_reporter.log`: start-ups, sends and errors. It never contains passwords or email contents, and it rolls over at about 1 MB. If something goes wrong, this is the file to send for support.

Your sales data never leaves your computer except in the report emails you send.

## Troubleshooting

| Problem | What to do |
|---|---|
| The report lands in spam | Open it, choose **Report not spam**, and add the sender to your contacts. A clear **Sender name** (Email Settings) also helps. |
| "Login failed" | Check the sender address and App Password. For Gmail it must be an App Password, not your normal password. Use **Test Connection** on Email Settings. |
| The daily report didn't arrive | The app must be running (in the tray). Check the tray icon's tooltip, Report History and the log. It retries 3 times a day if the internet is down. |
| Figures are missing for Today | Choose the **Sale date** column on the Sales Data page. Without a date column, the report covers the whole file. |
| "Your free trial has ended" | Enter a licence key on the Licence page. The Dashboard keeps working in the meantime. |

## Limitations

- Windows only. The app runs on macOS and Linux from source, but only a Windows installer is provided.
- The daily report sends only while the app is running (in the tray is enough). It isn't a background service.
- One business, one sales file and one to-do list per installation. Only the first sheet of a workbook is read.
- Reports are sent by email only (no SMS or WhatsApp yet).
- A licence key isn't tied to one computer, and the installer isn't code-signed yet.

## Roadmap

- WhatsApp or SMS delivery, and M-Pesa payment for licences.
- Several branches or sales files in one report.
- Direct import from popular point-of-sale systems.
- A code-signed installer, so Windows stops warning on install, and an in-app update check.
- Licence keys tied to one computer.
- One-click backup and restore of settings, history and the to-do list.

---

## For developers

### Run from source

The repository uses one shared virtual environment at its root. From the repository root in PowerShell:

```powershell
.\venv\Scripts\Activate.ps1
cd "Automation and Productivity\Sales Reporter"
pip install -r requirements.txt
python sales_reporter.py               # the desktop app (same as python -m app.gui)
python sales_reporter.py --background  # start straight in the tray
python main.py                         # send the report once from the command line
```

Set `SALES_REPORTER_DATA_DIR` to keep settings and history in another folder, for example a USB drive. For a quick test without the credential store, `GMAIL_APP_PASSWORD` in the repository's `.env` file is used as a fallback. Never commit `.env`.

### Project layout

| Path | What's there |
|---|---|
| `app/gui.py` | Main window, sidebar, tray and start-up (`run_app`) |
| `app/pages/` | One file per page: dashboard, business, sales data, email settings, report history, to-do list, licence, help |
| `app/support.py` | The support phone, email and website shown on the Help and Licence pages |
| `app/reporting.py` | Reads the sales file and calculates the figures and low-stock list |
| `app/report_job.py` | Builds and sends the report (used by the app, the scheduler and `main.py`) |
| `app/scheduler.py`, `app/daily_job.py`, `app/tray.py` | The daily schedule, what the morning email holds, and the tray icon |
| `app/todos.py` | The to-do list (todos.db) |
| `app/licence.py` | Trial and offline licence keys |
| `app/config.py`, `app/history.py`, `app/logs.py` | Settings, Report History database and log file |
| `app/theme.py`, `app/theme.qss`, `app/assets/` | Colours, stylesheet and icons |
| `packaging/` | PyInstaller spec, Inno Setup script, build script and EULA |
| `tools/licence_admin.py` | Seller's tool for making licence keys |
| `landing/index.html` | The product's landing page |

### Configuration

`config.json` in the data folder holds every setting. The app writes it as you save each page, so you rarely need to edit it by hand. The main keys are `business_name`, `currency`, `sales_file` (absolute, or relative to the app folder), `column_mapping`, `date_column`, `report_period`, `sender_email`, `sender_name` (blank means "<business name> Reports"), `recipient_email` (comma-separated), `smtp_host`, `smtp_port`, `smtp_security` (`STARTTLS` or `SSL`), `smtp_username`, `schedule_enabled`, `schedule_time`, `schedule_period`, `daily_contents` (`report`, `todo` or `both`), `daily_combine` (one email or two), `theme` and `licence_key`. The App Password is stored in the system keyring under the service `SalesReporter`, never in this file. A damaged `config.json` is renamed and the app starts with defaults.

### Tests

```powershell
pip install -r requirements-dev.txt
pytest
```

The tests never send email or touch your real settings, keyring or log. GUI tests run headless (`QT_QPA_PLATFORM=offscreen`). On a minimal Linux machine, Qt first needs `sudo apt-get install -y libegl1 libgl1 libxkbcommon0 libfontconfig1 libdbus-1-3 libglib2.0-0`. CI runs the suite on every pull request.

### Build the Windows installer

Every pull request that touches the app, and every push to `main`, runs the **Sales Reporter installer** workflow. It builds the installer on Windows, checks that the app starts, and attaches `SalesReporter-Setup` to the run. Download it from the run's **Artifacts** in the Actions tab, or start a build with **Run workflow**.

To build on your own PC, install [Inno Setup 6](https://jrsoftware.org/isdl.php), then run `.\packaging\build_windows.ps1` from this folder. The installer appears in `installer_output\`.

Release checklist:

1. Licensing is set up (below) and `app/licence_public_key.pem` is committed. Otherwise the build warns that licensing is off.
2. `__version__` in `app/version.py` is bumped. Upgrades install over the old version.
3. Test the installer on a clean Windows PC before sending it out.
4. Tag the release and push the tag. The tag's number must match `__version__`:

   ```
   git tag sales-reporter-v1.0.0
   git push origin sales-reporter-v1.0.0
   ```

   The workflow builds the installer and publishes a GitHub Release with `SalesReporter-Setup.exe` attached. The landing page and the Install link above always point at the newest release.

### Landing page

`landing/index.html` is the product's web page. The **Sales Reporter landing page** workflow publishes it to GitHub Pages whenever it changes on `main`, at [https://g-ouma.github.io/Specialization/](https://g-ouma.github.io/Specialization/). One-time setup: in the repository's **Settings > Pages**, set **Source** to **GitHub Actions**. The support phone and email are in `SITE` near the bottom of the file.

### Licence keys (seller)

Keys are Ed25519-signed and say who they're for and their last day. The app checks them offline against `app/licence_public_key.pem`. If that file is missing, licensing is off.

```powershell
python tools/licence_admin.py init                                   # once: creates your signing key
python tools/licence_admin.py make --customer "Oludhe Retail" --months 1
python tools/licence_admin.py make --customer "Oludhe Retail" --until 2027-12-31
```

`init` puts the private key in `%USERPROFILE%\SalesReporterLicensing\` and writes the public key into the app. **Never share or commit the private key, and back it up.** Without it you can't make keys that existing customers' apps accept. Every key you make is logged in `keys_issued.csv` next to it. Customers paste the printed `SR1-...` key, never the private key.

### Technology

Python 3.12, PySide6 (Qt) with QtCharts, pandas and openpyxl, SQLite, keyring, platformdirs, cryptography (Ed25519), smtplib, PyInstaller, Inno Setup, pytest and GitHub Actions.
