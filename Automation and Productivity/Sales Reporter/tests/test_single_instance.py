import uuid

import pytest
from PySide6.QtCore import QCoreApplication, QElapsedTimer
from PySide6.QtWidgets import QApplication

from app.single_instance import SingleInstance, default_server_name


@pytest.fixture(scope="module")
def app():
    yield QApplication.instance() or QApplication([])


def process_until(condition, timeout_ms=3000):
    timer = QElapsedTimer()
    timer.start()
    while not condition() and timer.elapsed() < timeout_ms:
        QCoreApplication.processEvents()
    return condition()


def test_first_copy_claims_and_second_copy_wakes_it(app):
    name = f"SalesReporterTest-{uuid.uuid4().hex}"
    first = SingleInstance(name)
    shown = []
    first.show_requested.connect(lambda: shown.append(True))
    assert first.claim()

    second = SingleInstance(name)
    assert not second.claim()
    assert process_until(lambda: shown)
    first.release()


def test_after_release_a_new_copy_can_claim(app):
    name = f"SalesReporterTest-{uuid.uuid4().hex}"
    first = SingleInstance(name)
    assert first.claim()
    first.release()

    again = SingleInstance(name)
    assert again.claim()
    again.release()


def test_server_name_is_per_user_and_safe():
    name = default_server_name()
    assert name.startswith("SalesReporter-")
    assert all(ch.isalnum() or ch in "-_" for ch in name)
