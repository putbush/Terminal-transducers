"""Таблица реальных переходов выбранного запроса."""

from tkinter import ttk

from morphology import CASE_TAGS, NUMBER_TAGS


def transition_rows(path):
    """Показывает чтение, запись и накопленный выход для каждого перехода."""
    names = {tag: name.capitalize() + " число" for name, tag in NUMBER_TAGS.items()}
    names.update({tag: name.capitalize() + " падеж" for name, tag in CASE_TAGS.items()})
    result, rows = "", []
    for source, target, read, write in path:
        if write is not None:
            result += write
        rows.append((names.get(read, read) if read is not None else "ε",
                     write if write is not None else "ε", result or "ε"))
    return rows


class TransitionTable(ttk.Frame):
    def __init__(self, parent):
        super().__init__(parent)
        self.columnconfigure(0, weight=1)
        self.rowconfigure(0, weight=1)
        style = ttk.Style(self)
        style.configure("Transitions.Treeview", rowheight=32, font=("Segoe UI", 12))
        style.configure("Transitions.Treeview.Heading", font=("Segoe UI", 11, "bold"))
        self.table = ttk.Treeview(self, columns=("read", "write", "result"), show="headings",
                                  selectmode="none", style="Transitions.Treeview")
        for column, title, width in (("read", "Читаем", 260), ("write", "Записываем", 160),
                                     ("result", "Результат после шага", 450)):
            self.table.heading(column, text=title, anchor="w")
            self.table.column(column, width=width, minwidth=100, anchor="w")
        self.table.grid(row=0, column=0, sticky="nsew")
        scrollbar = ttk.Scrollbar(self, orient="vertical", command=self.table.yview)
        scrollbar.grid(row=0, column=1, sticky="ns")
        self.table.configure(yscrollcommand=scrollbar.set)
        self.table.tag_configure("stripe", background="#f3f6fa")
        self.table.tag_configure("last", foreground="#168449", font=("Segoe UI", 12, "bold"))

    def clear(self):
        """Убирает строки предыдущего запроса."""
        rows = self.table.get_children()
        if rows:
            self.table.delete(*rows)

    def show(self, path):
        """Сразу выводит весь найденный путь, начиная с пустого результата."""
        self.clear()
        rows = transition_rows(path)
        for index, row in enumerate(rows):
            tags = ["stripe"] if index % 2 else []
            if index == len(rows) - 1:
                tags.append("last")
            self.table.insert("", "end", values=row, tags=tags)
        self.table.yview_moveto(0)
