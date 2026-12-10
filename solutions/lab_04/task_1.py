from typing import Any, Iterable, Iterator


def consume(iterable: Iterable[Any]) -> list[Any]:
    """Собирает элементы iterable, вручную используя iter() и next()."""
    iterator = iter(iterable)
    result: list[Any] = []
    while True:
        try:
            item = next(iterator)
            result.append(item)
        except StopIteration:
            break
    return result


def my_enumerate(iterable: Iterable[Any], start: int = 0) -> Iterator[tuple[int, Any]]:
    """Упрощенный аналог встроенной функции enumerate()."""
    index = start
    iterator = iter(iterable)
    while True:
        try:
            item = next(iterator)
            yield index, item
            index += 1
        except StopIteration:
            break


def my_zip(first: Iterable[Any], second: Iterable[Any]) -> Iterator[tuple[Any, Any]]:
    """Упрощенный аналог встроенной функции zip() для двух источников."""
    iter_first = iter(first)
    iter_second = iter(second)
    while True:
        try:
            item_first = next(iter_first)
            item_second = next(iter_second)
            yield item_first, item_second
        except StopIteration:
            break


if __name__ == "__main__":
    values = [10, 20, 30]
    iterator = iter(values)

    print("iterator is values:", iterator is values)
    print("iter(iterator) is iterator:", iter(iterator) is iterator)
    print(next(iterator))
    print(next(iterator))
    print(next(iterator))
    # print(next(iterator))  # Возбуждает исключение StopIteration

    print("\nПроверка consume():")
    print("Список:", consume([1, 2, 3]))
    print("Кортеж:", consume((4, 5, 6)))
    print("Строка:", consume("abc"))
    print("range:", consume(range(3)))

    partial_iter = iter([100, 200, 300, 400])
    next(partial_iter)
    print("Частично использованный итератор:", consume(partial_iter))

    sample_list = [1, 2, 3]
    print("\nПовторный обход списка:")
    print("1-й проход:", consume(sample_list))
    print("2-й проход:", consume(sample_list))

    sample_iter = iter(sample_list)
    print("\nПовторный обход итератора:")
    print("1-й проход:", consume(sample_iter))
    print("2-й проход:", consume(sample_iter))

    print("\nПроверка my_enumerate() и my_zip():")
    print("my_enumerate:", list(my_enumerate("xyz", start=1)))
    gen = (x * 10 for x in range(4))
    print("my_zip:", list(my_zip([1, 2, 3, 4, 5], gen)))

    from task_2 import StepRange

    sr = StepRange(2, 10, 3)
    print("my_enumerate + StepRange:", list(my_enumerate(sr)))
    print("my_zip + StepRange:", list(my_zip(sr, "ABCDE")))
