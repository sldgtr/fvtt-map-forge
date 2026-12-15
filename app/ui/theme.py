from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication


def apply_theme(app: QApplication) -> None:
    app.setStyle("Fusion")
    palette = QPalette()
    colors = {
        QPalette.ColorRole.Window: "#24272d", QPalette.ColorRole.WindowText: "#e4e7ec",
        QPalette.ColorRole.Base: "#191c22", QPalette.ColorRole.AlternateBase: "#292d35",
        QPalette.ColorRole.Text: "#e4e7ec", QPalette.ColorRole.Button: "#333944",
        QPalette.ColorRole.ButtonText: "#e4e7ec", QPalette.ColorRole.Highlight: "#377d85",
        QPalette.ColorRole.HighlightedText: "#ffffff", QPalette.ColorRole.ToolTipBase: "#333944",
        QPalette.ColorRole.ToolTipText: "#ffffff",
        QPalette.ColorRole.PlaceholderText: "#929bab",
    }
    for role, color in colors.items():
        palette.setColor(role, QColor(color))
    app.setPalette(palette)
    app.setStyleSheet("""
        QToolBar { spacing: 4px; padding: 5px; border-bottom: 1px solid #444a55; }
        QToolButton { padding: 6px; } QToolButton:checked { background: #377d85; }
        QGroupBox { font-weight: bold; margin-top: 12px; padding-top: 16px; }
        QGroupBox::title { subcontrol-origin: margin; left: 8px; }
        QPushButton { padding: 6px 12px; } QSpinBox, QDoubleSpinBox { min-height: 24px; }
        QStatusBar { border-top: 1px solid #444a55; }
    """)
