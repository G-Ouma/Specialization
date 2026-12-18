"""What the scheduler sends each morning: the sales report, the to-do list, or both.

Both can go as one combined email or as two. When they go separately, each part is marked once
it's sent, so a retry after a failed report doesn't send the to-do list a second time.
"""
from datetime import date

from app.config import load_config, save_config
from app.report_job import send_report_now, send_todo_reminder
from app.todos import open_todos

REPORT = "report"
TODO = "todo"
BOTH = "both"
CONTENTS = {REPORT: "Sales report", TODO: "To-do list", BOTH: "Both"}


def _mark_sent(key, today):
    config = load_config()
    config[key] = today
    save_config(config)


def send_daily_emails(config, period=None, today=None):
    """Send today's morning email(s). Returns the recipients of whatever went out ([] if nothing did)."""
    today = (today or date.today()).isoformat()
    contents = config.get("daily_contents", REPORT)
    if contents == TODO:
        return send_todo_reminder(config)
    if contents != BOTH:
        return send_report_now(config, period=period)
    if config.get("daily_combine", True):
        return send_report_now(config, period=period, todos=open_todos() or None)  # no empty to-do box

    recipients = []
    for key, send in (("schedule_todo_sent", lambda: send_todo_reminder(config)), ("schedule_report_sent", lambda: send_report_now(config, period=period))):
        if load_config().get(key) == today:
            continue  # sent on an earlier try today
        recipients = send() or recipients
        _mark_sent(key, today)
    return recipients
