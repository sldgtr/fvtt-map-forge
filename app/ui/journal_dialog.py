"""Reviewable Journal candidates, with original source text always available."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSplitter,
    QTextBrowser,
    QTextEdit,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
)


class JournalDialog(QDialog):
    def __init__(self, adventure):
        super().__init__(adventure)
        self.adventure = adventure
        self.current = None
        self.setWindowTitle("Journal 候选审核 · 修改的是结构稿，原文保留")
        self.resize(1150, 800)
        layout = QVBoxLayout(self)
        split = QSplitter()
        self.tree = QTreeWidget()
        self.tree.setHeaderLabels(["Journal / 页面", "状态"])
        self.tree.setColumnWidth(0, 240)
        split.addWidget(self.tree)
        self.content = QTextEdit()
        split.addWidget(self.content)
        self.source = QTextBrowser()
        split.addWidget(self.source)
        split.setSizes([250, 550, 350])
        layout.addWidget(QLabel("左侧选择页面，中间为可编辑结构稿，右侧为不可变原文；保存页面后再接受该 Journal。"))
        self.title = QLineEdit()
        layout.addWidget(self.title)
        layout.addWidget(split, 1)
        buttons = QHBoxLayout()
        for label, callback in [("保存当前页面修改", self.save_page), ("接受当前 Journal", self.accept_entry), ("接受全部候选", self.accept_all)]:
            button = QPushButton(label)
            button.clicked.connect(callback)
            buttons.addWidget(button)
        layout.addLayout(buttons)
        self.tree.itemClicked.connect(self.select)
        self.refresh()

    def refresh(self):
        self.tree.clear()
        for journal in self.adventure.bundle.graph.journals:
            item = QTreeWidgetItem(self.tree, [journal.title, journal.status])
            item.setData(0, Qt.ItemDataRole.UserRole, (journal.id, ""))
            for page in journal.pages:
                child = QTreeWidgetItem(item, [page.title, page.audience])
                child.setData(0, Qt.ItemDataRole.UserRole, (journal.id, page.id))
        self.tree.expandAll()

    def select(self, item, _column):
        self.current = item.data(0, Qt.ItemDataRole.UserRole)
        jid, pid = self.current
        journal = next(j for j in self.adventure.bundle.graph.journals if j.id == jid)
        page = next((p for p in journal.pages if p.id == pid), journal.pages[0] if journal.pages else None)
        if page:
            self.current = jid, page.id
            self.title.setText(page.title)
            self.content.setHtml(page.html)
            section = next(s for s in self.adventure.bundle.graph.sections if s.id == page.section_id)
            self.source.setPlainText(f"{page.source.pdf} · p{page.source.page}\n\n{section.raw_text}")

    def save_page(self):
        if not self.current:
            return
        jid, pid = self.current
        def change(graph):
            journal = next(j for j in graph.journals if j.id == jid)
            page = next(p for p in journal.pages if p.id == pid)
            page.html, page.title = self.content.toHtml(), self.title.text().strip() or page.title
            journal.status = "proposed"
        self.adventure.edit("编辑 Journal 页面", change)
        self.refresh()

    def accept_entry(self):
        if self.current:
            self.adventure.edit("接受 Journal", lambda graph: setattr(next(j for j in graph.journals if j.id == self.current[0]), "status", "accepted"))
            self.refresh()

    def accept_all(self):
        def change(graph):
            for journal in graph.journals:
                journal.status = "accepted"
        self.adventure.edit("接受全部 Journal", change)
        self.refresh()
