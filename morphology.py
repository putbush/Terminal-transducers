"""Построение одного FST по словарю и моделям склонения."""

import json
from pathlib import Path

from fst import FST

DATA = Path(__file__).parent / 'data'
NUMBERS = ('единственное', 'множественное')
CASES = (
    'именительный',
    'родительный',
    'дательный',
    'винительный',
    'творительный',
    'предложный',
)
NUMBER_TAGS = dict(zip(NUMBERS, ('+ЕД', '+МН')))
CASE_TAGS = dict(zip(CASES, ('+ИМ', '+РОД', '+ДАТ', '+ВИН', '+ТВ', '+ПР')))
POSITIONS = tuple((number, case) for number in NUMBERS for case in CASES)
LETTERS = set('абвгдеёжзийклмнопрстуфхцчшщъыьэюя')


def load_json(path):
    """Читает JSON с понятным сообщением об ошибке."""
    try:
        return json.loads(Path(path).read_text(encoding='utf-8'))
    except (OSError, ValueError) as error:
        raise ValueError(
            f'Не удалось прочитать {Path(path).name}: {error}'
        ) from error


def tokens_for(lemma, number, case):
    """Представляет лемму буквами, а каждый признак — одной меткой."""
    return tuple(lemma) + (NUMBER_TAGS[number], CASE_TAGS[case])


def spell_ending(stem, ending):
    """Учитывает написание начала окончания после особых согласных."""
    if ending and stem[-1] in 'гкхжчшщ' and ending[0] == 'ы':
        ending = 'и' + ending[1:]
    if ending and stem[-1] in 'жшчщ' and ending[0] in 'яю':
        ending = {'я': 'а', 'ю': 'у'}[ending[0]] + ending[1:]
    return ending


def ending_for(entry, models, number, case):
    """Выбирает окончание с учётом одушевлённости и орфографии."""
    model = models[entry['model']]
    if entry['animate'] and case == 'винительный':
        if number == 'множественное' or model['animate_singular']:
            case = 'родительный'
    ending = model['endings'][number][case]
    return spell_ending(entry['stem'], ending)


def exception_for(entry, number, case):
    """Возвращает особую форму или None."""
    return entry.get('overrides', {}).get(number, {}).get(case)


def validate_models(models):
    """Проверяет таблицы окончаний и настройки одушевлённости."""
    if not isinstance(models, dict) or not models:
        raise ValueError('В models.json нужен непустой объект моделей.')
    for code, model in models.items():
        if not isinstance(model, dict) or not isinstance(
            model.get('name'), str
        ):
            raise ValueError(f'Модель {code}: укажите name.')
        if not isinstance(model.get('animate_singular'), bool):
            raise ValueError(
                f'Модель {code}: animate_singular должно быть true или false.'
            )
        endings = model.get('endings', {})
        for number, case in POSITIONS:
            if not isinstance(endings, dict) or not isinstance(
                endings.get(number), dict
            ):
                raise ValueError(
                    f'Модель {code}: нет таблицы числа «{number}».'
                )
            ending = endings[number].get(case)
            if not isinstance(ending, str) or not set(ending) <= LETTERS:
                raise ValueError(
                    f'Модель {code}: неверное окончание, {number}, {case}.'
                )


def validate_entries(entries, models):
    """Проверяет структуру словаря до построения графа."""
    if not isinstance(entries, list):
        raise ValueError('Словарь должен быть массивом записей JSON.')
    seen = set()
    for index, entry in enumerate(entries, 1):
        if not isinstance(entry, dict):
            raise ValueError(f'Запись {index}: нужен объект JSON.')
        for field in ('lemma', 'stem', 'model', 'animate'):
            if field not in entry:
                raise ValueError(f'Запись {index}: отсутствует поле {field}.')
        lemma = entry['lemma']
        for field in ('lemma', 'stem'):
            text = entry[field]
            if (
                not isinstance(text, str)
                or not text
                or not set(text) <= LETTERS
            ):
                raise ValueError(
                    f'Запись {index}, {field}: нужны строчные русские буквы.'
                )
        if lemma in seen:
            raise ValueError(f'Повторная лемма в словаре: {lemma}.')
        seen.add(lemma)
        if not isinstance(entry['model'], str) or entry['model'] not in models:
            raise ValueError(f'Слово «{lemma}»: неизвестная модель склонения.')
        if not isinstance(entry['animate'], bool):
            raise ValueError(
                f'Слово «{lemma}»: animate должно быть true или false.'
            )
        overrides = entry.get('overrides', {})
        if not isinstance(overrides, dict):
            raise ValueError(
                f'Слово «{lemma}»: overrides должно быть объектом.'
            )
        for number, forms in overrides.items():
            if number not in NUMBERS or not isinstance(forms, dict):
                raise ValueError(
                    f'Слово «{lemma}»: неверное число в overrides.'
                )
            for case, form in forms.items():
                if (
                    case not in CASES
                    or not isinstance(form, str)
                    or not form
                    or not set(form) <= LETTERS
                ):
                    raise ValueError(
                        f'Слово «{lemma}»: неверная особая форма.'
                    )


def compile_dictionary(entries, models):
    """Соединяет пути лемм с общими продолжениями числа и падежа."""
    machine = FST()
    final = machine.new_state()
    machine.finals.add(final)
    prefixes = {}
    exception_prefixes = {}
    groups = {}

    def continuation(entry):
        endings = tuple(
            None
            if exception_for(entry, n, c) is not None
            else ending_for(entry, models, n, c)
            for n, c in POSITIONS
        )
        if endings in groups:
            return groups[endings]
        start = machine.new_state()
        groups[endings] = start
        for number in NUMBERS:
            number_state = machine.new_state()
            machine.add_transition(start, number_state, NUMBER_TAGS[number])
            for case in CASES:
                ending = endings[POSITIONS.index((number, case))]
                if ending is None:
                    continue
                machine.add_output(
                    number_state, ending, final, read=CASE_TAGS[case]
                )
        return start

    for entry in entries:
        lemma, stem = entry['lemma'], entry['stem']
        state = machine.start
        length = max(len(lemma), len(stem))
        for index in range(length):
            read = lemma[index] if index < len(lemma) else None
            write = stem[index] if index < len(stem) else None
            if index == length - 1:
                machine.add_transition(state, continuation(entry), read, write)
            else:
                key = (state, read, write)
                if key not in prefixes:
                    prefixes[key] = machine.new_state()
                    machine.add_transition(state, prefixes[key], read, write)
                state = prefixes[key]
        for number, case in POSITIONS:
            form = exception_for(entry, number, case)
            if form is None:
                continue
            state = machine.start
            for token in tokens_for(lemma, number, case)[:-1]:
                key = (state, token)
                if key not in exception_prefixes:
                    target = machine.new_state()
                    machine.add_transition(state, target, token)
                    exception_prefixes[key] = target
                state = exception_prefixes[key]
            machine.add_output(state, form, final, read=CASE_TAGS[case])  # type: ignore
    return machine, len(groups)


class Morphology:
    def __init__(self, lexicon=None, entries=None):
        self.models = load_json(DATA / 'models.json')
        validate_models(self.models)
        self.entries = (
            load_json(lexicon or DATA / 'lexicon.json')
            if entries is None
            else entries
        )
        validate_entries(self.entries, self.models)
        self.words = {entry['lemma']: entry for entry in self.entries}
        self.machine, self.group_count = compile_dictionary(
            self.entries, self.models
        )

    def generate(self, lemma, number='единственное', case='именительный'):
        """Возвращает словоформу и путь, найденные только проходом по FST."""
        if not isinstance(lemma, str) or not lemma.strip():
            raise ValueError('Введите лемму — начальную форму слова.')
        lemma = lemma.strip().lower()
        if number not in NUMBERS or case not in CASES:
            raise ValueError('Выберите число и падеж из списков.')
        if lemma not in self.words:
            raise ValueError(
                f'Слова «{lemma}» нет в словаре. Добавьте запись в data/lexicon.json.'
            )
        answers = self.machine.run(tokens_for(lemma, number, case))
        if len(answers) != 1:
            raise ValueError(
                'В словаре или графе ошибка: запрос должен давать ровно одну форму.'
            )
        form, path = next(iter(answers.items()))
        return {
            'lemma': lemma,
            'number': number,
            'case': case,
            'form': form,
            'path': path,
        }
