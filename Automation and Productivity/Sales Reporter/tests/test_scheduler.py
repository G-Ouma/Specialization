import smtplib
from datetime import datetime

import pytest
from PySide6.QtWidgets import QApplication

from app import scheduler
from app.config import load_config, save_config
from app.scheduler import ReportScheduler, describe_next_send, is_due, parse_time


@pytest.fixture(scope="module")
def app():
    yield QApplication.instance() or QApplication([])


def schedule(**overrides):
    return {"schedule_enabled": True, "schedule_time": "08:00", "schedule_last_sent": "", **overrides}


MORNING = datetime(2026, 12, 18, 7, 59)
AFTER = datetime(2026, 12, 18, 8, 0)


def test_parse_time():
    assert parse_time("08:30") == (8, 30)
    assert parse_time(" 23:00 ") == (23, 0)
    assert parse_time("25:00") is None
    assert parse_time("") is None


def test_is_due_only_after_the_time_and_once_a_day():
    assert not is_due(schedule(), MORNING)
    assert is_due(schedule(), AFTER)
    assert is_due(schedule(), datetime(2026, 12, 18, 22, 15))  # PC was off at 8: catch up later
    assert not is_due(schedule(schedule_last_sent="2026-12-18"), AFTER)
    assert is_due(schedule(schedule_last_sent="2026-12-17"), AFTER)


def test_is_due_is_false_when_off_or_without_a_valid_time():
    assert not is_due(schedule(schedule_enabled=False), AFTER)
    assert not is_due(schedule(schedule_time="soon"), AFTER)


def test_describe_next_send():
    assert describe_next_send(schedule(schedule_enabled=False), AFTER) == "Automatic daily report is off."
    assert describe_next_send(schedule(), MORNING) == "Next report: today at 08:00."
    assert describe_next_send(schedule(), AFTER) == "Today's report is due now (08:00)."
    assert describe_next_send(schedule(schedule_last_sent="2026-12-18"), AFTER).endswith("tomorrow at 08:00.")


class Clock:
    def __init__(self, now):
        self.now = now

    def __call__(self):
        return self.now


def turn_schedule_on(**overrides):
    config = load_config()
    config.update(schedule(**overrides))
    save_config(config)


def run_check(job, app):
    started = job.check()
    if started:
        job.task.wait()
        app.processEvents()
    return started


@pytest.fixture
def sends(monkeypatch):
    calls = []

    def fake_send(config, period=None):
        calls.append(period)
        if isinstance(fake_send.error, Exception):
            raise fake_send.error
        return ["owner@example.com"]

    fake_send.error = None
    monkeypatch.setattr(scheduler, "send_daily_emails", fake_send)
    return calls, fake_send


def test_sends_once_when_due_and_marks_the_day(app, sends):
    calls, _ = sends
    turn_schedule_on(schedule_period="Yesterday")
    clock = Clock(AFTER)
    job = ReportScheduler(clock=clock)
    sent = []
    job.report_sent.connect(sent.append)

    assert run_check(job, app)
    assert not run_check(job, app)

    assert calls == ["Yesterday"]
    assert sent == [["owner@example.com"]]
    assert load_config()["schedule_last_sent"] == "2026-12-18"


def test_does_nothing_before_the_time_or_when_off(app, sends):
    calls, _ = sends
    turn_schedule_on()
    assert not run_check(ReportScheduler(clock=Clock(MORNING)), app)
    turn_schedule_on(schedule_enabled=False)
    assert not run_check(ReportScheduler(clock=Clock(AFTER)), app)
    assert calls == []


def test_sends_again_the_next_day(app, sends):
    calls, _ = sends
    turn_schedule_on(schedule_last_sent="2026-12-18")
    clock = Clock(AFTER)
    job = ReportScheduler(clock=clock)
    assert not run_check(job, app)

    clock.now = datetime(2026, 12, 19, 8, 1)
    assert run_check(job, app)
    assert len(calls) == 1


def test_a_failure_is_retried_later_then_given_up(app, sends):
    calls, fake_send = sends
    fake_send.error = smtplib.SMTPServerDisconnected("gone")
    turn_schedule_on()
    clock = Clock(AFTER)
    job = ReportScheduler(clock=clock)
    failures = []
    job.report_failed.connect(failures.append)

    assert run_check(job, app)
    assert not run_check(job, app)  # waits for the retry time
    assert "Trying again in 30 minutes" in failures[0]

    clock.now = datetime(2026, 12, 18, 8, 30)
    assert run_check(job, app)
    clock.now = datetime(2026, 12, 18, 9, 0)
    assert run_check(job, app)
    clock.now = datetime(2026, 12, 18, 12, 0)
    assert not run_check(job, app)  # three tries a day at most

    assert len(calls) == scheduler.MAX_ATTEMPTS
    assert "No more tries today" in failures[-1]
    assert load_config()["schedule_last_sent"] == ""


def test_failure_message_is_friendly_for_settings_problems(app, sends):
    _, fake_send = sends
    fake_send.error = ValueError("No email password saved.")
    turn_schedule_on()
    job = ReportScheduler(clock=Clock(AFTER))
    failures = []
    job.report_failed.connect(failures.append)

    run_check(job, app)

    assert failures[0].startswith("No email password saved. Trying again")


def test_a_new_day_resets_the_tries(app, sends):
    calls, fake_send = sends
    fake_send.error = ValueError("offline")
    turn_schedule_on()
    clock = Clock(AFTER)
    job = ReportScheduler(clock=clock)
    job.attempts = scheduler.MAX_ATTEMPTS
    job.attempt_day = AFTER.date()
    assert not run_check(job, app)

    clock.now = datetime(2026, 12, 19, 8, 0)
    assert run_check(job, app)


def test_a_damaged_settings_file_is_skipped(app, sends, monkeypatch):
    monkeypatch.setattr(scheduler, "load_config", lambda: (_ for _ in ()).throw(ValueError("bad json")))
    assert not ReportScheduler(clock=Clock(AFTER)).check()
