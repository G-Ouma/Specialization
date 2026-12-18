from datetime import date
from unittest.mock import MagicMock

import pandas as pd
import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

from app import daily_job, report_job, todos
from app.config import load_config, save_config
from app.credentials import save_password
from app.report_template import add_todos_to_report, generate_html_report, generate_text_report


@pytest.fixture(scope="module")
def app():
    yield QApplication.instance() or QApplication([])


# ---------- storage ----------

def test_add_tick_and_clear_tasks():
    first = todos.add_todo("  Order   sugar ")
    second = todos.add_todo("Pay rent")
    todos.set_done(first)

    listed = todos.list_todos()
    assert [t["text"] for t in listed] == ["Pay rent", "Order sugar"]  # open first
    assert listed[1]["done"] and listed[1]["done_at"]
    assert todos.open_todos() == ["Pay rent"]

    assert todos.clear_done() == 1
    todos.delete_todo(second)
    assert todos.list_todos() == []


def test_empty_task_is_refused_and_long_ones_trimmed():
    with pytest.raises(ValueError):
        todos.add_todo("   ")
    todos.add_todo("x" * 500)
    assert len(todos.open_todos()[0]) == todos.MAX_LENGTH


def test_unticking_reopens_a_task():
    task = todos.add_todo("Call supplier")
    todos.set_done(task)
    todos.set_done(task, False)
    assert todos.open_todos() == ["Call supplier"]


# ---------- emails ----------

def report_parts():
    metrics = {"total_revenue": 100.0, "total_transactions": 2, "top_selling_item": "Unga", "top_selling_quantity": 3}
    return metrics, pd.DataFrame(columns=["stock_on_hand", "restock_level"])


def test_combined_report_puts_tasks_first_and_escapes_them():
    metrics, low = report_parts()
    html, text = add_todos_to_report(generate_html_report(metrics, low), generate_text_report(metrics, low), ["Order <sugar>"])

    assert html.index("To-do List") < html.index("Sales Summary")
    assert "Order &lt;sugar&gt;" in html
    assert text.index("[ ] Order <sugar>") < text.index("Sales Summary")


CONFIG = {
    "sales_file": "data/sales.csv", "column_mapping": {}, "currency": "KES", "business_name": "Shop",
    "sender_email": "sender@example.com", "recipient_email": "owner@example.com",
    "smtp_host": "smtp.gmail.com", "smtp_port": 587, "smtp_username": "", "smtp_security": "STARTTLS",
}


@pytest.fixture
def sent(monkeypatch):
    send = MagicMock()
    monkeypatch.setattr(report_job, "send_email", send)
    save_password("sender@example.com", "pw")
    return send


def test_todo_reminder_email(sent):
    todos.add_todo("Order sugar")

    assert report_job.send_todo_reminder(dict(CONFIG)) == ["owner@example.com"]

    args, kwargs = sent.call_args
    assert args[3].startswith("To-do List - ")
    assert "Order sugar" in args[4] and "[ ] Order sugar" in kwargs["text_content"]


def test_todo_reminder_skips_an_empty_list(sent):
    assert report_job.send_todo_reminder(dict(CONFIG)) == []
    sent.assert_not_called()


def test_todo_reminder_does_not_need_the_sales_file(sent):
    todos.add_todo("Order sugar")
    assert report_job.send_todo_reminder(dict(CONFIG, sales_file="missing.csv")) == ["owner@example.com"]


def test_todo_reminder_explains_mail_server_errors(monkeypatch):
    import smtplib

    todos.add_todo("Order sugar")
    save_password("sender@example.com", "pw")
    monkeypatch.setattr(report_job, "send_email", MagicMock(side_effect=smtplib.SMTPAuthenticationError(535, b"no")))
    with pytest.raises(ValueError, match="Login failed"):
        report_job.send_todo_reminder(dict(CONFIG))


def test_report_subject_names_the_period():
    from datetime import datetime

    assert report_job.report_subject("17 December 2026") == "Daily Sales Report - 17 December 2026"
    assert report_job.report_subject("All sales in the file", now=datetime(2026, 12, 18)) == "Daily Sales Report - 18 December 2026"
    assert report_job.report_subject("17 December 2026", with_todos=True) == "Sales Report and To-do List - 17 December 2026"


# ---------- the morning job ----------

@pytest.fixture
def calls(monkeypatch):
    log = []
    monkeypatch.setattr(daily_job, "send_report_now", lambda config, period=None, todos=None: log.append(("report", period, todos)) or ["r@example.com"])
    monkeypatch.setattr(daily_job, "send_todo_reminder", lambda config: log.append(("todo",)) or ["r@example.com"])
    return log


def test_report_only_is_the_default(calls):
    daily_job.send_daily_emails({}, period="Yesterday")
    assert calls == [("report", "Yesterday", None)]


def test_todo_only(calls):
    daily_job.send_daily_emails({"daily_contents": "todo"})
    assert calls == [("todo",)]


def test_both_in_one_email(calls):
    todos.add_todo("Order sugar")
    daily_job.send_daily_emails({"daily_contents": "both", "daily_combine": True}, period="Yesterday")
    assert calls == [("report", "Yesterday", ["Order sugar"])]


def test_both_as_two_emails_never_repeats_a_part_on_retry(calls, monkeypatch):
    today = date(2026, 12, 18)
    config = {"daily_contents": "both", "daily_combine": False}
    failing = {"report": True}

    def report(config, period=None, todos=None):
        calls.append(("report",))
        if failing["report"]:
            raise ValueError("offline")
        return ["r@example.com"]

    monkeypatch.setattr(daily_job, "send_report_now", report)
    with pytest.raises(ValueError):
        daily_job.send_daily_emails(config, today=today)
    failing["report"] = False
    daily_job.send_daily_emails(config, today=today)

    assert calls == [("todo",), ("report",), ("report",)]
    assert load_config()["schedule_todo_sent"] == "2026-12-18"


# ---------- pages ----------

def test_todo_page_add_tick_delete(app):
    from app.pages.todo_page import TodoPage

    page = TodoPage()
    page.task_input.setText("Order sugar")
    page.add_task()
    page.task_input.setText("Pay rent")
    page.add_button.click()
    assert page.task_list.count() == 2 and page.task_input.text() == ""

    page.task_list.item(0).setCheckState(Qt.CheckState.Checked)
    assert todos.open_todos() == ["Pay rent"]
    assert page.task_list.item(1).font().strikeOut()  # ticked task moves down, struck through

    page.clear_completed()
    assert page.task_list.count() == 1
    page.task_list.setCurrentRow(0)
    page.delete_selected()
    assert page.task_list.count() == 0


def test_todo_page_refuses_an_empty_task(app):
    from app.pages.todo_page import TodoPage

    page = TodoPage()
    page.add_task()
    assert page.status.text() == "Type a task first."


def test_email_settings_saves_what_to_send(app):
    from app.pages.email_settings import EmailSettingsPage

    page = EmailSettingsPage()
    page.sender_input.setText("shop@gmail.com")
    page.recipient_input.setText("owner@example.com")
    page.host_input.setText("smtp.gmail.com")
    page.schedule_enabled_input.setChecked(True)
    assert not page.daily_combine_input.isEnabled()

    page.daily_contents_input.setCurrentIndex(page.daily_contents_input.findData("both"))
    assert page.daily_combine_input.isEnabled()
    page.daily_combine_input.setCurrentIndex(1)
    page.save_settings()

    config = load_config()
    assert config["daily_contents"] == "both" and config["daily_combine"] is False

    page.daily_contents_input.setCurrentIndex(page.daily_contents_input.findData("todo"))
    assert not page.schedule_period_input.isEnabled()
