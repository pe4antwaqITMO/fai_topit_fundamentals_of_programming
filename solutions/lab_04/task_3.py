import tracemalloc
from collections import deque
from itertools import islice
from typing import Any, Iterable, Iterator


def read_measurements(lines: Iterable[str]) -> Iterator[float]:
    """Преобразует непустые строки в вещественные числа."""
    for line in lines:
        stripped = line.strip()
        if stripped:
            yield float(stripped)


def filter_range(values: Iterable[float], minimum: float, maximum: float) -> Iterator[float]:
    """Пропускает только значения из закрытого диапазона."""
    for val in values:
        if minimum <= val <= maximum:
            yield val


def moving_average(values: Iterable[float], window_size: int) -> Iterator[float]:
    """Выдает скользящее среднее для заданного размера окна."""
    if window_size <= 0:
        raise ValueError("Размер окна должен быть положительным целым числом.")
    window: deque[float] = deque(maxlen=window_size)
    current_sum = 0.0
    for val in values:
        if len(window) == window_size:
            current_sum -= window[0]
        window.append(val)
        current_sum += val
        if len(window) == window_size:
            yield current_sum / window_size


def take(n: int, iterable: Iterable[Any]) -> Iterator[Any]:
    """Лениво возвращает первые n элементов итерируемого объекта."""
    if n < 0:
        raise ValueError("Количество элементов n не может быть отрицательным.")
    return islice(iterable, n)


def drop(n: int, iterable: Iterable[Any]) -> Iterator[Any]:
    """Лениво пропускает первые n элементов и выдает остальные."""
    if n < 0:
        raise ValueError("Количество элементов n не может быть отрицательным.")
    return islice(iterable, n, None)


def batch(iterable: Iterable[Any], size: int) -> Iterator[list[Any]]:
    """Группирует элементы потока в пакеты фиксированного размера size."""
    if size <= 0:
        raise ValueError("Размер пакета должен быть положительным.")
    iterator = iter(iterable)
    while True:
        chunk = list(islice(iterator, size))
        if not chunk:
            break
        yield chunk


if __name__ == "__main__":
    raw_lines = ["10.0", "", "12.5", "100.0", "11.5", "13.0", "9.5"]

    pipeline = moving_average(filter_range(read_measurements(raw_lines), 5.0, 20.0), window_size=2)
    print("Первое значение:", next(pipeline))
    print("Второе значение:", next(pipeline))
    print("Остаток конвейера:", list(pipeline))
    print("Повторный обход исчерпанного генератора:", list(pipeline))

    fresh_pipeline = moving_average(
        filter_range(read_measurements(raw_lines), 5.0, 20.0), window_size=2
    )
    print("Новый конвейер:", list(fresh_pipeline))

    even_squares = [x**2 for x in range(1, 21) if x % 2 == 0]
    words = ["python", "", "iterator", "yield", "   ", "data"]
    word_lengths = {len(w) for w in words if w.strip()}
    squares_dict = {x: x**2 for x in range(1, 11)}
    large_sum = sum(x**2 for x in range(1, 100_001))

    print("\nВключения и генераторное выражение:")
    print("Квадраты четных (1..20):", even_squares)
    print("Множество длин непустых строк:", word_lengths)
    print("Словарь квадратов (1..10):", squares_dict)
    print("Сумма квадратов (1..100000):", large_sum)

    stream = moving_average(
        filter_range(read_measurements(str(i % 20) for i in range(50)), 2.0, 18.0), 3
    )
    batches = list(batch(take(6, drop(2, stream)), size=2))
    print("\nПакеты после drop(2) -> take(6) -> batch(2):", batches)

    source_data = [str(i % 50) for i in range(100_000)]

    tracemalloc.start()
    lazy_res = sum(moving_average(filter_range(read_measurements(source_data), 5.0, 45.0), 5))
    _, lazy_peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    tracemalloc.start()
    step_1 = [float(line.strip()) for line in source_data if line.strip()]
    step_2 = [v for v in step_1 if 5.0 <= v <= 45.0]
    step_3 = [sum(step_2[i : i + 5]) / 5 for i in range(len(step_2) - 4)]
    eager_res = sum(step_3)
    _, eager_peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    print(f"\nСравнение памяти (100 000 элементов):")
    print(f"Ленивый конвейер: пик = {lazy_peak / 1024:.2f} КБ (сумма = {lazy_res:.1f})")
    print(f"Списки на каждом этапе: пик = {eager_peak / 1024:.2f} КБ (сумма = {eager_res:.1f})")
