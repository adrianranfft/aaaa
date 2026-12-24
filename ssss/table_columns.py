"""Header actions for the two flat SSSS result tables."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QInputDialog, QMenu

from aaaa_common.i18n import _


class TableColumns:
    def __init__(self, tree, refresh):
        self.tree = tree
        self.refresh = refresh
        self.filters = {}
        self.column = None
        self.descending = False
        header = tree.q.header()
        self.labels = [tree.q.headerItem().text(i) for i in range(header.count())]
        header.setSectionsClickable(True)
        header.sectionClicked.connect(self.sort)
        header.setContextMenuPolicy(Qt.CustomContextMenu)
        header.customContextMenuRequested.connect(self.menu)
        self.update_labels()

    def update_labels(self):
        item = self.tree.q.headerItem()
        for i, label in enumerate(self.labels):
            prefix = "▼ " if self.descending else "▲ "
            title = (prefix if i == self.column else "") + label
            if i in self.filters:
                title = "● " + title + " · " + self.filters[i]
            item.setText(i, title)
            item.setToolTip(i, title + "\n" + _("Klick zum Sortieren, Rechtsklick zum Filtern"))

    def sort(self, column):
        self.descending = self.column == column and not self.descending
        self.column = column
        self.update_labels()
        self.refresh()

    def menu(self, pos):
        header = self.tree.q.header()
        i = header.logicalIndexAt(pos)
        if i < 0:
            return
        menu = QMenu()
        edit = menu.addAction(_("Spalte filtern …"))
        clear = menu.addAction(_("Alle Spaltenfilter löschen"))
        clear.setEnabled(bool(self.filters))
        reset = menu.addAction(_("Sortierung zurücksetzen"))
        reset.setEnabled(self.column is not None)
        action = menu.exec(header.mapToGlobal(pos))
        if action == edit:
            value, ok = QInputDialog.getText(self.tree.q, self.labels[i],
                                            _("Enthält (leer zum Löschen)"), text=self.filters.get(i, ""))
            if not ok:
                return
            if value.strip():
                self.filters[i] = value.strip()
            else:
                self.filters.pop(i, None)
        elif action == clear:
            self.filters.clear()
        elif action == reset:
            self.column = None
        else:
            return
        self.update_labels()
        self.refresh()

    def populate(self, rows):
        """Rebuild in visual order so keyboard navigation uses the same IDs."""
        terms = [(i, s.casefold()) for i, s in self.filters.items()]
        visible = [(key, values) for key, values in rows
                   if all(term in str(values[i]).casefold() for i, term in terms)]
        i = self.column
        if i is not None:
            numeric = self.tree.columns[i] in ("frame", "len", "dist", "clear")

            def sort_key(row):
                text = str(row[1][i]).strip()
                if text in ("", "–"):
                    return (not self.descending, 0)
                return (self.descending, float(text.rstrip(" %")) if numeric else text.casefold())

            visible.sort(key=sort_key, reverse=self.descending)
        tree = self.tree
        tree.q.clear()
        tree.items.clear()
        for key, values in visible:
            tree.insert("", "end", iid=key, values=values)
