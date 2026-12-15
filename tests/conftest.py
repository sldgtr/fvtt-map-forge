import pytest
from PySide6.QtWidgets import QApplication


@pytest.hookimpl(wrapper=True, tryfirst=True)
def pytest_runtest_teardown(item):
    """Tests exercise dirty state, then discard their own documents on teardown."""
    for widget in QApplication.topLevelWidgets():
        if hasattr(widget, "files") and hasattr(widget, "undo_stack"):
            widget.files.imported = False
            widget.undo_stack.setClean()
    yield
