import os
from dotenv import load_dotenv
from datetime import datetime

from app.config import load_config, validate_config, resolve_sales_file_path
from app.reporting import generate_sales_report
from app.report_template import generate_html_report
from app.email_service import send_email
from app.credentials import get_password


def main():

    load_dotenv()

    config = load_config()
    errors = validate_config(config)

    if errors:
        raise ValueError("\n".join(errors))

    report = generate_sales_report(resolve_sales_file_path(config["sales_file"]), config["column_mapping"])

    metrics = report["metrics"]
    low_stock = report["low_stock"]

    report_date = datetime.now().strftime("%d %B %Y")
    html_content = generate_html_report(metrics, low_stock, config["currency"], config["business_name"])

    app_password = get_password(config["smtp_username"] or config["sender_email"]) or os.getenv("GMAIL_APP_PASSWORD")

    if not app_password:
        raise ValueError("Missing GMAIL_APP_PASSWORD in .env file")

    send_email(
        config["sender_email"],
        app_password,
        config["recipient_email"],
        f"Daily Sales Report - {report_date}",
        html_content,
        smtp_host=config["smtp_host"],
        smtp_port=config["smtp_port"],
        smtp_security=config["smtp_security"],
        smtp_username=config["smtp_username"]
    )

    print("\nSales report successfully emailed!")
    print(f"Recipient: {config['recipient_email']}")

if __name__ == "__main__":
    main()