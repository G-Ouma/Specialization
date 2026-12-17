from PySide6.QtCore import QThread, Signal


class BackgroundTask(QThread):
    """Run a function on a worker thread so the window stays responsive.

    Connect to `succeeded` (gets the function's return value) and `failed`
    (gets the exception). Both are delivered on the UI thread.
    """

    succeeded = Signal(object)
    failed = Signal(object)

    def __init__(self, function, *args, parent=None, **kwargs):
        super().__init__(parent)
        self.function = function
        self.args = args
        self.kwargs = kwargs

    def run(self):
        try:
            result = self.function(*self.args, **self.kwargs)
        except Exception as error:
            self.failed.emit(error)
        else:
            self.succeeded.emit(result)
