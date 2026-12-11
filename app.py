"""Окно генератора: запрос, ответ и таблица переходов."""

import queue
import threading
import tkinter as tk
from tkinter import ttk

from morphology import CASES, NUMBERS, Morphology
from transitions import TransitionTable


class GeneratorApp:
    def __init__(self, root, model=None):
        self.root, self.model = root, None
        self.messages = queue.Queue()
        root.title("Морфологический генератор")
        root.geometry("1200x800")
        root.minsize(900, 630)
        root.configure(background="white")
        style = ttk.Style(root)
        style.theme_use("clam")
        style.configure("TFrame", background="white")
        style.configure("TLabel", background="white", font=("Segoe UI", 11))
        style.configure("TButton", font=("Segoe UI", 11), padding=(10, 6))
        style.configure("TCombobox", font=("Segoe UI", 11), padding=5)
        body = ttk.Frame(root, padding=20)
        body.pack(fill="both", expand=True)
        body.columnconfigure(0, weight=1)
        body.rowconfigure(2, weight=1)
        inputs = ttk.Frame(body)
        inputs.grid(row=0, column=0, sticky="ew")
        self.lemma = tk.StringVar(value="лампа")
        self.number = tk.StringVar(value=NUMBERS[1])
        self.case = tk.StringVar(value=CASES[0])
        for column, title in enumerate(("Лемма", "Число", "Падеж")):
            ttk.Label(inputs, text=title).grid(row=0, column=column, sticky="w", pady=(0, 5))
        self.entry = ttk.Entry(inputs, textvariable=self.lemma, font=("Segoe UI", 13), width=20)
        self.entry.grid(row=1, column=0, sticky="ew", padx=(0, 12), ipady=4)
        self.number_box = ttk.Combobox(inputs, textvariable=self.number, values=NUMBERS, state="readonly", width=20)
        self.number_box.grid(row=1, column=1, sticky="ew", padx=(0, 12))
        self.case_box = ttk.Combobox(inputs, textvariable=self.case, values=CASES, state="readonly", width=20)
        self.case_box.grid(row=1, column=2, sticky="ew", padx=(0, 12))
        self.button = ttk.Button(inputs, text="Загрузка…", command=self.generate, state="disabled")
        self.button.grid(row=1, column=3, sticky="ew")
        inputs.columnconfigure(0, weight=1)
        self.result = tk.StringVar(value="")
        self.result_label = ttk.Label(body, textvariable=self.result, foreground="#168449",
                                      font=("Segoe UI", 25, "bold"), wraplength=1100)
        self.result_label.grid(row=1, column=0, sticky="w", pady=(14, 10))
        self.transitions = TransitionTable(body)
        self.transitions.grid(row=2, column=0, sticky="nsew")
        for variable in (self.lemma, self.number, self.case):
            variable.trace_add("write", self.clear_result)
        root.bind("<Return>", lambda event: self.generate())
        root.bind("<Configure>", self.on_resize)
        if model is None:
            threading.Thread(target=self.load_model, daemon=True).start()
            root.after(80, self.poll_loading)
        else:
            self.set_model(model)

    def on_resize(self, event):
        """Не даёт сообщению об ошибке выйти за границы окна."""
        if event.widget == self.root:
            self.result_label.configure(wraplength=max(400, event.width - 45))

    def clear_result(self, *args):
        """При изменении запроса убирает устаревшие ответ и таблицу."""
        if self.model is not None:
            self.result.set("")
            self.transitions.clear()

    def load_model(self):
        """В фоне строит FST; обращения к tkinter здесь отсутствуют."""
        try:
            model = Morphology()
            self.messages.put((model, None))
        except Exception as error:
            self.messages.put((None, str(error)))

    def poll_loading(self):
        """Получает результат загрузки в основном потоке окна."""
        try:
            model, error = self.messages.get_nowait()
        except queue.Empty:
            self.root.after(80, self.poll_loading)
            return
        if error:
            self.button.configure(text="Ошибка загрузки")
            self.result_label.configure(foreground="#b93835", font=("Segoe UI", 12))
            self.result.set(error + " Исправьте данные и перезапустите программу.")
        else:
            self.set_model(model)

    def set_model(self, model):
        """Разрешает генерацию после построения общего графа."""
        self.model = model
        self.button.configure(text="Получить форму", state="normal")
        self.entry.focus_set()

    def generate(self):
        """Получает форму через FST и сразу показывает все переходы пути."""
        if self.model is None:
            return
        try:
            result = self.model.generate(self.lemma.get(), self.number.get(), self.case.get())
            self.result.set(result["form"])
            self.result_label.configure(foreground="#168449", font=("Segoe UI", 25, "bold"))
            self.transitions.show(result["path"])
        except ValueError as error:
            self.result_label.configure(foreground="#b93835", font=("Segoe UI", 12))
            self.result.set(str(error))
            self.transitions.clear()


def main():
    """Запускает единственный пользовательский интерфейс."""
    root = tk.Tk()
    GeneratorApp(root)
    root.mainloop()
