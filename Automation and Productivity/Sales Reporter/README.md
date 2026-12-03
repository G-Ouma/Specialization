# Daily Sales Reporter

A Python automation tool that turns a sales CSV into a daily business summary and emails it as a formatted HTML report.

It is designed for small retailers and distributors who currently calculate sales performance and check stock levels manually.

## What it does

- Calculates total sales revenue from quantity sold and unit price.
- Counts unique transactions.
- Identifies the best-selling product and quantity sold.
- Checks each product's latest recorded stock against its restock level.
- Builds an HTML email with sales metrics and inventory alerts.
- Sends the report through Gmail SMTP.

## Example results

The included `sales.csv` contains 12 sample transactions. Processing that dataset produces:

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

1. The user updates `sales.csv` with the latest sales records.
2. The script reads the CSV using pandas.
3. It calculates revenue, transaction count and product sales totals.
4. It checks the latest stock value recorded for each product.
5. It creates a plain-text and HTML email report.
6. It connects to Gmail using SMTP with STARTTLS and sends the report to the configured recipient.

## Input format

The script expects `sales.csv` with these columns:

| Column | Purpose |
|---|---|
| `transaction_id` | Transaction identifier |
| `item_name` | Product name |
| `quantity_sold` | Quantity sold |
| `price` | Selling price per unit |
| `stock_on_hand` | Latest recorded stock level |
| `restock_level` | Minimum desired stock level |

Example:

```csv
transaction_id,item_name,quantity_sold,price,stock_on_hand,restock_level
T001,Unga,3,180,12,10
T002,Milk,2,70,8,10
T003,Bread,4,65,15,8
```

Use consistent product names across rows. When a product appears more than once, quantities are added for the best-seller calculation. The inventory check uses the last stock and restock values recorded for that product in the CSV.

## Setup

This project uses the shared virtual environment at the root of the Specialization repository.

From the repository root in PowerShell:

```powershell
.\\venv\\Scripts\\Activate.ps1
cd "Automation and Productivity\\Sales Reporter"
pip install -r requirements.txt
```

If the shared virtual environment does not exist yet, create it from the repository root using the instructions in the main repository README.

## Email configuration

Create a local `.env` file for this project with:

```env
GMAIL_ADDRESS=your_email@gmail.com
GMAIL_APP_PASSWORD=your_gmail_app_password
RECIPIENT_EMAIL=recipient@example.com
```

The script uses Gmail SMTP:

- Server: `smtp.gmail.com`
- Port: `587`
- Encryption: STARTTLS

A Gmail App Password is required. Enable 2-Step Verification on the Google account, then create an App Password from [Google Account App Passwords](https://myaccount.google.com/apppasswords).

Never commit the `.env` file or publish an App Password. Use placeholder values in any example configuration file.

## Run the report

Update `sales.csv`, then run:

```powershell
python main.py
```

The script calculates the report and sends it to the configured recipient. On successful delivery, it prints a confirmation message and the recipient address.

**Important:** Running the script sends a real email. Configure and verify the recipient before executing it.

## Technology

- Python
- pandas
- python-dotenv
- smtplib
- email.message
- Gmail SMTP

## Current scope and limitations

- The report is generated when the script is run manually.
- Automatic daily scheduling with Windows Task Scheduler is not implemented yet.
- Input is currently read from a CSV file.
- Email delivery depends on Gmail authentication and recipient mail-server handling; inbox placement is not guaranteed.
- The sample dataset is demonstration data, not a live business feed.

## Possible next improvements

- Schedule daily or weekly report delivery.
- Add weekly and monthly summaries.
- Track historical sales and trends.
- Support multiple recipients.
- Add report attachments or dashboard exports.
- Improve input validation and delivery logging.

---

**Project status:** Core CSV analysis and email delivery implemented; automatic scheduling remains planned.
