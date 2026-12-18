# Daily Sales Reporter

A Python tool that turns a sales spreadsheet (CSV or Excel `.xlsx`) into a daily business summary. It has two parts:

- **Desktop app** (PySide6): a dashboard with live sales metrics, business settings, sales file selection and a Light/Dark theme.
- **Email report**: builds the same summary and emails it as a formatted HTML report, either from the app's **Send Report Now** button or with `python main.py`.

It is designed for small retailers and distributors who currently calculate sales performance and check stock levels manually.

## What it does

- Calculates total sales revenue from quantity sold and unit price.
- Counts unique transactions.
- Identifies the best-selling product and quantity sold.
- Checks each product's latest recorded stock against its restock level.
- Builds an HTML email with sales metrics and inventory alerts.
- Sends the report through Gmail SMTP, or any SMTP server using STARTTLS or SSL.
- Exports the Dashboard as a printable A4 PDF (summary, top items, low stock), and any saved report from Report History.
- Walks new users through setup on first launch (business name, sales file with automatic column matching, email), with a Run Setup Wizard Again button on Business Settings.
- Shows the key metrics in a desktop dashboard that refreshes from the sales file, with charts of revenue by day (or month) and the top 5 items by revenue, and a table of low-stock products with the most urgent first.

## Example results

The included `data/sales.csv` contains 12 sample transactions. Processing that dataset produces:

| Metric | Result |
|---|---:|
| Total revenue | KES 5,045.00 |
| Unique transactions | 12 |
| Best-selling product | Unga |
| Quantity of best-selling product | 12 units |

**Products requiring restocking**

| Product | Stock on hand | Restock level |
|---|---:|---:|
| Milk | 8 | 10 |
| Sugar | 6 | 10 |
| Cooking Oil | 4 | 8 |

These figures are calculated from the sample CSV included in this repository.

## Sample output

The screenshots below show a successful run of the script and the formatted email report delivered to the configured test recipient.

**Terminal execution**

![Daily Sales Reporter terminal output](screenshots/terminal%20shot.png)

**Generated email report**

![Daily Sales Reporter email report](screenshots/gmail%20shot.png)

## How it works

1. The user updates the sales file (by default `data/sales.csv`) with the latest sales records.
2. The app reads the CSV, or the first sheet of an Excel workbook, using pandas.
3. It calculates revenue, transaction count and product sales totals.
4. It checks the latest stock value recorded for each product.
5. It creates a plain-text and HTML email report.
6. It connects to the mail server (Gmail by default) over STARTTLS or SSL and sends the report to the configured recipients.

## Input format

The report expects a sales file, either a `.csv` or an Excel `.xlsx` workbook (first sheet, headings in the first row), with these columns:

| Column | Purpose |
|---|---|
| `transaction_id` | Transaction identifier |
| `item_name` | Product name |
| `quantity_sold` | Quantity sold |
| `price` | Selling price per unit |
| `stock_on_hand` | Latest recorded stock level |
| `restock_level` | Minimum desired stock level |
| `date` (optional) | Sale date, such as `17/12/2026` or `2026-12-17`. Lets you report on Today, This week and so on. |

Example:

```csv
transaction_id,item_name,quantity_sold,price,stock_on_hand,restock_level,date
T001,Unga,3,180,12,10,2026-12-01
T002,Milk,2,70,8,10,2026-12-01
T003,Bread,4,65,15,8,2026-12-03
```

Column names can differ in your own file: match them to these fields on the desktop app's Sales Data page, or under `column_mapping` in `config.json` (see [Configuration](#configuration)).

Dates can be day-first (`17/12/2026`) or year-first (`2026-12-17`). With a date column, sales figures cover only the chosen period, and the stock check uses the latest record up to the end of that period.

Use consistent product names across rows. When a product appears more than once, quantities are added for the best-seller calculation. The inventory check uses the last stock and restock values recorded for that product in the file.

In Excel, date cells formatted as dates work as they are. The older `.xls` format is not supported: save it as `.xlsx` first.

## Setup

This project uses the shared virtual environment at the root of the Specialization repository.

From the repository root in PowerShell:

```powershell
.\venv\Scripts\Activate.ps1
cd "Automation and Productivity\Sales Reporter"
pip install -r requirements.txt
```

If the shared virtual environment does not exist yet, create it from the repository root using the instructions in the main repository README.

`requirements.txt` installs pandas, openpyxl, platformdirs, python-dotenv, keyring and PySide6. On Linux, PySide6 also needs a few system libraries (see [Running the tests](#running-the-tests)).

## Run the desktop app

From the `Sales Reporter` folder, with the virtual environment active:

```powershell
python -m app.gui
```

The window has a sidebar with these pages:

| Page | What it does |
|---|---|
| Dashboard | Pick a **Period** (All data, Today, Yesterday, This week, This month or a custom range) once a date column is chosen. Shows total revenue, transaction count, top-selling item and number of low-stock products. **Refresh Dashboard** re-reads the sales file. If the file cannot be read, the error is shown under the cards. **Send Report Now** emails the report for the period on screen in the background, so the window stays usable, and shows who it went to or what went wrong. |
| Business Settings | Sets the business name and reporting currency (KES, USD, EUR, GBP, TZS, UGX, ZAR). Saving updates the dashboard. |
| Sales Data | **Browse** picks a CSV or Excel file and lists its column headings in a dropdown for each required field. Matching headings are selected for you. An optional **Sale Date** dropdown turns on date filtering. **Save Sales Data Settings** checks that every field has its own column, then saves the file and mapping for the dashboard and email report. |
| Email Settings | Sender, one or more recipients (separated by commas), SMTP host, port, security and an optional SMTP username. The App Password is saved in your computer's credential store, never in `config.json`. **Test Connection** logs in to the mail server without sending anything, and explains the problem in plain words if it fails. |
| Report History | Every report the app has tried to send, newest first: date, sent or failed, period, revenue, transactions, top item, low-stock count and recipients. Filter by Sent or Failed, hover over a failed row to see why, and double-click a row (or use **Open Report**) to see the email exactly as it was sent. |

The **Appearance** dropdown at the bottom of the sidebar switches between Light and Dark themes. The choice is saved.

Each page lives in its own file under `app/pages/` (`dashboard.py`, `business_settings.py`, `sales_data.py`, `email_settings.py`, `report_history.py`). `app/gui.py` only builds the window, the sidebar and the theme, and `app/theme.py` holds the colours and stylesheet. To change one page, open its file.

## Configuration

Settings live in `config.json` in your user's app-data folder, so an installed copy of the app can always save them and they never end up in git:

| System | Folder |
|---|---|
| Windows | `C:\Users\<you>\AppData\Local\SalesReporter` |
| macOS | `~/Library/Application Support/SalesReporter` |
| Linux | `~/.local/share/SalesReporter` |

The exact path is shown at the bottom of the Business Settings page, with an **Open Data Folder** button. To keep the data somewhere else (for example on a USB drive), set the `SALES_REPORTER_DATA_DIR` environment variable to that folder.

The file is created with defaults the first time the app or report runs, and the desktop app updates it as you save settings. Older versions kept `config.json` and `report_history.db` in the `Sales Reporter` folder. They are copied to the new folder the first time you run this version, and the old files are left where they are, so you can delete them once everything looks right.

### Log file

The app and `python main.py` write a log to `logs/sales_reporter.log` in the same folder: when the app started, each report sent or failed (with the reason), and the full details of any unexpected error. It never contains passwords or email contents. The file rolls over at about 1 MB and keeps three older copies (`sales_reporter.log.1` to `.3`), so it can't fill the disk. If a customer reports a problem, ask them to send this file.

```json
{
    "business_name": "My Business",
    "sales_file": "data/sales.csv",
    "currency": "KES",
    "sender_email": "your_email@gmail.com",
    "recipient_email": "owner@example.com, manager@example.com",
    "smtp_host": "smtp.gmail.com",
    "smtp_port": 587,
    "smtp_username": "",
    "smtp_security": "STARTTLS",
    "theme": "Light",
    "date_column": "date",
    "report_period": "Today",
    "column_mapping": {
        "transaction_id": "transaction_id",
        "item_name": "item_name",
        "quantity_sold": "quantity_sold",
        "price": "price",
        "stock_on_hand": "stock_on_hand",
        "restock_level": "restock_level"
    }
}
```

- `sales_file` is a `.csv` or `.xlsx` file. It can be relative to the `Sales Reporter` app folder (as with the bundled `data/sales.csv`) or an absolute path.
- `column_mapping` maps each field the report needs to the heading used in your file. The Sales Data page sets it for you.
- `date_column` is the heading that holds the sale date. Leave it empty to report on the whole file.
- `report_period` is the period last picked on the Dashboard (`All data`, `Today`, `Yesterday`, `This week` or `This month`). `python main.py` reports on this period.
- `recipient_email` takes one address or several separated by commas.
- `smtp_username` is only needed when it differs from `sender_email`. `smtp_security` is `STARTTLS` or `SSL`.

Report history is kept in `report_history.db` (SQLite) in the same app-data folder. Both **Send Report Now** and `python main.py` add to it.

The email report checks this file before sending and stops with a list of problems if, for example, an email address is invalid or the sales file does not exist.

## Email password

The email report needs an SMTP password. For Gmail this is an App Password: enable 2-Step Verification on the Google account, then create one from [Google Account App Passwords](https://myaccount.google.com/apppasswords).

The report looks for the password in two places, in this order:

1. **The system keyring** (Windows Credential Manager, macOS Keychain or the Linux Secret Service), stored under the service name `SalesReporter` and your SMTP username (or sender email). The easiest way to save it is the **App password** field on the Email Settings page. From a terminal, without leaving it in your shell history:

   ```powershell
   python -c "import getpass; from app.credentials import save_password; save_password('your_email@gmail.com', getpass.getpass('App Password: '))"
   ```

2. **`GMAIL_APP_PASSWORD`** in the shared `.env` file at the repository root:

   ```env
   GMAIL_APP_PASSWORD=your_gmail_app_password
   ```

Never commit the `.env` file or publish an App Password. Use placeholder values in any example configuration file.

## Send the email report

Set up the Email Settings page first. Then click **Send Report Now** on the Dashboard, or run this from the `Sales Reporter` folder:

```powershell
python main.py
```

Both validate the configuration, calculate the report and send it to the configured recipients. The script prints the recipient addresses when delivery succeeds.

Each email has a plain-text version that matches the HTML, a sender name (`<business name> Reports` unless you type your own in **Sender name** on the Email Settings page), and the Date and Message-ID headers mail clients normally add, so spam filters are less likely to flag it. If the first reports still land in spam, open one and choose **Report not spam**, and add the sender to the recipient's contacts.

**Important:** Both send a real email. Configure and verify the recipient before executing it.

### Daily report on a schedule

On the Email Settings page, tick **Send the report automatically every day**, pick a time (every half hour) and which sales to report on (Yesterday by default, which suits a morning report), then save.

- The app sends the report while it is open or sitting in the system tray. With the daily report on, closing the window keeps the app in the tray. Click the tray icon to open it again, or right-click it for **Send Report Now** and **Quit**.
- If the computer was off or asleep at the chosen time, the report goes out as soon as the app is running again that day. It is sent once a day at most.
- If a send fails (for example no internet), the app tries again every 30 minutes, three tries a day at most, and shows a tray notification each time. Every try appears in Report History and the log file.
- Start the app with `python -m app.gui --background` to go straight to the tray, for example from a Windows sign-in shortcut. The Windows installer sets this up for you (see below).

## Free trial and licence keys

Every new install gets a **14-day free trial**. After it ends, the Dashboard still works but reports can't be sent (from the app, the schedule or `python main.py`) until a licence key is entered on the **Licence** page. The sidebar shows the days left during the trial.

A key is a signed note saying who it's for and its last day, such as `SR1-eyJj...`. The app checks the signature offline with `app/licence_public_key.pem`, so keys can't be forged and no internet is needed. If that file is missing (a developer copy), licensing is switched off.

**Setting up licensing (once, on your own PC):**

```powershell
pip install -r requirements.txt
python tools/licence_admin.py init
```

This creates your private signing key in `%USERPROFILE%\SalesReporterLicensing\licence_private_key.pem` and writes `app/licence_public_key.pem`. Commit the public key. **Never share or commit the private key, and back it up**: without it you can't make keys that existing customers' apps accept. The `.gitignore` blocks it as a safety net.

**When a customer pays:**

```powershell
python tools/licence_admin.py make --customer "Oludhe Retail" --months 1
python tools/licence_admin.py make --customer "Oludhe Retail" --until 2027-12-31
```

Send them the printed key. Each key is also logged in `keys_issued.csv` next to the private key. To change the "how to buy" wording on the Licence page, edit `HOW_TO_BUY` in `app/pages/licence_page.py`.

Limits worth knowing: a key isn't tied to one PC, and a determined user could reset the trial by clearing both `config.json` and the saved credential. That's a fair trade for no server and no internet requirement.

## Build the Windows installer

The app ships as a normal Windows installer (`SalesReporter-Setup-<version>.exe`) built with PyInstaller and Inno Setup. It installs for the current user without needing an administrator, shows the licence agreement (`packaging/EULA.txt`), adds a Start menu entry, and by default starts the app in the tray at sign-in so the daily report goes out. Uninstalling keeps the customer's settings and history in `AppData\Local\SalesReporter`.

**Easiest: let GitHub build it.** Every PR that touches the app, and every push to `main`, runs the "Sales Reporter installer" workflow on Windows, checks the built app starts, and attaches the installer to the run. Open the run in the **Actions** tab and download **SalesReporter-Setup** under Artifacts. You can also start it by hand there with **Run workflow**.

**On your own PC:** install [Inno Setup 6](https://jrsoftware.org/isdl.php), then from the `Sales Reporter` folder in PowerShell:

```powershell
pip install -r requirements.txt
.\packaging\build_windows.ps1
```

The installer appears in `installer_output\`. For a release:

1. Run `python tools/licence_admin.py init` once and commit `app/licence_public_key.pem`, or the build has licensing switched off (the build prints a warning).
2. Bump `__version__` in `app/version.py`. The installer reads it, and upgrades install over the old version.
3. Test the installer on a clean Windows PC or VM before sending it to customers.

Only one copy of the app runs at a time: opening it again (for example from the Start menu while it is in the tray) brings up the running copy instead of starting a second one, so the daily report is never sent twice.

Windows SmartScreen may warn about an unsigned installer from a new publisher ("Windows protected your PC" > More info > Run anyway). A code-signing certificate removes that warning; it's worth buying once you have paying customers.

## Running the tests

Install the development requirements and run pytest from the `Sales Reporter` folder:

```powershell
pip install -r requirements-dev.txt
pytest
```

The tests never send email, and they use a temporary data folder, so your own settings and history are left alone.

The GUI tests in `tests/test_gui.py` run headless: `tests/conftest.py` sets `QT_QPA_PLATFORM=offscreen` so no window opens and no display is needed. To watch them against a real display, set `QT_QPA_PLATFORM` yourself (for example `windows` or `xcb`) before running pytest.

On Windows and macOS nothing else is needed. On a minimal Linux machine, a CI runner or a container, Qt needs some system libraries first. On Debian or Ubuntu:

```bash
sudo apt-get install -y libegl1 libgl1 libxkbcommon0 libfontconfig1 libdbus-1-3 libglib2.0-0
```

Without them, collecting `test_gui.py` fails with `ImportError: libEGL.so.1: cannot open shared object file`.

## Technology

- Python
- PySide6 (Qt for Python)
- pandas and openpyxl (Excel files)
- platformdirs (finds the app-data folder)
- python-dotenv
- keyring
- smtplib and email.message
- pytest

## Current scope and limitations

- Reports are sent only when you click **Send Report Now** or run the script.
- Automatic daily scheduling with Windows Task Scheduler is not implemented yet.
- Input is read from a CSV or `.xlsx` file. Only the first sheet of a workbook is used.
- Email delivery depends on Gmail authentication and recipient mail-server handling; inbox placement is not guaranteed.
- The sample dataset is demonstration data, not a live business feed.

## Possible next improvements

- Schedule daily or weekly report delivery.
- Add weekly and monthly summaries.
- Track historical sales and trends.
- Add report attachments or dashboard exports.
- Improve input validation and delivery logging.

---

**Project status:** CSV and Excel analysis, the desktop dashboard, date filters, email settings, sending from the app and report history are implemented. Automatic scheduling is planned.
