"""Real Qt launch with synthetic adventure and source/asset screenshots."""
import sys
from pathlib import Path

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication

from app.document.journals import build_journals
from app.document.pipeline import analyze_adventure
from app.ui.journal_dialog import JournalDialog
from app.ui.main_window import MainWindow
from app.ui.theme import apply_theme

sys.path.insert(0, str(Path("tests").resolve()))
from document_fixture import make_adventure


def main():
    output = Path("test-output/v3-ui")
    output.mkdir(parents=True, exist_ok=True)
    source = make_adventure(output / "blackstone-adventure.pdf")
    bundle = analyze_adventure(source)
    app = QApplication([])
    apply_theme(app)
    main = MainWindow()
    main.show()
    window = main.adventure
    window.install(bundle)
    window.show()
    window.select_id(bundle.graph.assets[0].id)
    def capture():
        window.grab().save(str(output / "adventure.png"))
        window.tabs.setCurrentIndex(1)
        window.select_id(bundle.graph.assets[1].id)
        QTimer.singleShot(300, finish)
    def finish():
        window.grab().save(str(output / "assets.png"))
        build_journals(window.bundle.graph)
        journal = JournalDialog(window)
        journal.show()
        item = journal.tree.topLevelItem(1).child(0)
        journal.select(item, 0)
        def finish_journal():
            journal.grab().save(str(output / "journals.png"))
            journal.close()
            window.imported = window.map_dirty = False
            main.files.imported = False
            app.quit()
        QTimer.singleShot(400, finish_journal)
    QTimer.singleShot(1200, capture)
    app.exec()


if __name__ == "__main__":
    main()
