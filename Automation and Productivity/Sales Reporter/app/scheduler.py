"""Send the report once a day at a chosen time while the app is open (or tucked away in the tray).

The rule is simple so it survives a PC that was off or asleep: once the chosen time has passed
and today's report hasn't gone out, send it. A failed send (no internet, say) is tried again
every RETRY_MINUTES, at most MAX_ATTEMPTS times a day, so a long outage doesn't fill Report
History with failures.
"""
import logging
from datetime import datetime, timedelta

from PySide6.QtCore import QObject, QTimer, Signal

from app.background import BackgroundTask
from app.config import load_config, save_config
from app.email_service import describe_email_error
from app.daily_job import send_daily_emails

logger = logging.getLogger(__name__)

# Every half hour, so the list stays short. Times are "HH:MM" strings, as saved in config.json.
SCHEDULE_TIMES = [f"{hour:02d}:{minute:02d}" for hour in range(24) for minute in (0, 30)]
SCHEDULE_PERIODS = ["Yesterday", "Today", "This week", "This month", "All data"]

CHECK_INTERVAL_MS = 30_000
RETRY_MINUTES = 30
MAX_ATTEMPTS = 3


def parse_time(value):
    """"08:30" -> (8, 30), or None if it isn't a valid time."""
    try:
        parsed = datetime.strptime(str(value).strip(), "%H:%M")
    except ValueError:
        return None
    return parsed.hour, parsed.minute


def scheduled_moment(config, day):
    """The datetime on `day` when the report should go out, or None if no valid time is set."""
    time = parse_time(config.get("schedule_time", ""))
    if time is None:
        return None
    return datetime(day.year, day.month, day.day, *time)


def is_due(config, now):
    """True if the daily report is switched on, its time has passed today and it hasn't been sent today."""
    if not config.get("schedule_enabled"):
        return False
    moment = scheduled_moment(config, now.date())
    if moment is None or now < moment:
        return False
    return config.get("schedule_last_sent", "") != now.date().isoformat()


def describe_next_send(config, now):
    """A short line for the settings page and tray tooltip, such as "Next report: today at 08:00"."""
    if not config.get("schedule_enabled"):
        return "Automatic daily report is off."
    moment = scheduled_moment(config, now.date())
    if moment is None:
        return "Pick a time for the daily report."
    time_text = moment.strftime("%H:%M")
    if config.get("schedule_last_sent", "") == now.date().isoformat():
        return f"Today's report has been sent. Next report: tomorrow at {time_text}."
    if now < moment:
        return f"Next report: today at {time_text}."
    return f"Today's report is due now ({time_text})."


class ReportScheduler(QObject):
    """Checks the clock every 30 seconds and sends the report when it is due.

    `clock` is a function returning the current datetime; tests pass a fake one.
    """

    sending = Signal()
    report_sent = Signal(list)
    report_failed = Signal(str)

    def __init__(self, parent=None, clock=datetime.now, interval_ms=CHECK_INTERVAL_MS):
        super().__init__(parent)
        self.clock = clock
        self.task = None
        self.task_config = {}
        self.attempt_day = None
        self.attempts = 0
        self.next_retry = None
        self.timer = QTimer(self)
        self.timer.setInterval(interval_ms)
        self.timer.timeout.connect(self.check)

    def start(self):
        self.timer.start()
        self.check()

    def stop(self):
        self.timer.stop()

    def is_busy(self):
        return self.task is not None and self.task.isRunning()

    def check(self):
        """Start a send if one is due. Returns True if it started one."""
        if self.is_busy():
            return False
        try:
            config = load_config()
        except Exception:
            # A damaged settings file is reported when the app starts; just wait for it to be fixed.
            return False

        now = self.clock()
        if self.attempt_day != now.date():
            self.attempt_day, self.attempts, self.next_retry = now.date(), 0, None
        if not is_due(config, now) or self.attempts >= MAX_ATTEMPTS:
            return False
        if self.next_retry is not None and now < self.next_retry:
            return False

        self.attempts += 1
        logger.info("Sending the scheduled daily report (attempt %d of %d)", self.attempts, MAX_ATTEMPTS)
        self.task_config = config
        self.task = BackgroundTask(send_daily_emails, config, period=config.get("schedule_period", "Yesterday"), parent=self)
        self.task.succeeded.connect(self.on_sent)
        self.task.failed.connect(self.on_failed)
        self.task.start()
        self.sending.emit()
        return True

    def on_sent(self, recipients):
        self.next_retry = None
        try:
            config = load_config()
            config["schedule_last_sent"] = self.clock().date().isoformat()
            save_config(config)
        except Exception:
            # Without this mark the report would go out again on the next check, so stop for today.
            logger.exception("Could not record that today's report was sent")
            self.attempts = MAX_ATTEMPTS
        self.report_sent.emit(list(recipients))

    def on_failed(self, error):
        config = self.task_config
        if not isinstance(error, ValueError):
            error = describe_email_error(error, config.get("smtp_host", ""), config.get("smtp_port", ""))
        if self.attempts < MAX_ATTEMPTS:
            self.next_retry = self.clock() + timedelta(minutes=RETRY_MINUTES)
            message = f"{error} Trying again in {RETRY_MINUTES} minutes."
        else:
            message = f"{error} No more tries today. Use Send Report Now once it's fixed."
        self.report_failed.emit(message)
