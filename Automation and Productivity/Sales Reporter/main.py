import logging

from dotenv import load_dotenv

from app.logs import install_crash_logging, setup_logging
from app.report_job import send_report_now


def main():
    load_dotenv()
    setup_logging()
    install_crash_logging()
    logging.getLogger(__name__).info("Sending report from the command line")
    recipients = send_report_now()

    print("\nSales report successfully emailed!")
    print(f"Recipient: {', '.join(recipients)}")


if __name__ == "__main__":
    main()
