from dotenv import load_dotenv

from app.report_job import send_report_now


def main():
    load_dotenv()
    recipients = send_report_now()

    print("\nSales report successfully emailed!")
    print(f"Recipient: {', '.join(recipients)}")


if __name__ == "__main__":
    main()
