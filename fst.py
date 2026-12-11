"""Конечный трансдьюсер и поиск принимающих путей."""


class FST:
    def __init__(self):
        self.start = 0
        self.finals = set()
        self.transitions = {0: []}

    def new_state(self):
        """Создаёт состояние и возвращает его номер."""
        state = len(self.transitions)
        self.transitions[state] = []
        return state

    def add_transition(self, source, target, read=None, write=None):
        """Добавляет переход; None обозначает пустую метку ε."""
        edge = (read, write, target)
        if edge not in self.transitions[source]:
            self.transitions[source].append(edge)

    def add_output(self, source, text, target, read=None):
        """Записывает текст, читая заданную метку на первом переходе."""
        if not text:
            self.add_transition(source, target, read)
            return
        for index, letter in enumerate(text):
            next_state = target if index == len(text) - 1 else self.new_state()
            self.add_transition(source, next_state, read if index == 0 else None, letter)
            source = next_state

    def run(self, tokens):
        """Находит результаты и по одному реальному пути для каждого."""
        tokens = tuple(tokens)
        answers = {}
        output = []
        path = []
        active = set()

        def walk(state, position):
            if (state, position) in active:
                raise ValueError("В графе обнаружен цикл без чтения входа.")
            active.add((state, position))
            if state in self.finals and position == len(tokens):
                answers.setdefault("".join(output), list(path))
            for read, write, target in self.transitions[state]:
                if read is None:
                    next_position = position
                elif position < len(tokens) and tokens[position] == read:
                    next_position = position + 1
                else:
                    continue
                path.append((state, target, read, write))
                if write is not None:
                    output.append(write)
                walk(target, next_position)
                if write is not None:
                    output.pop()
                path.pop()
            active.remove((state, position))

        walk(self.start, 0)
        return answers
