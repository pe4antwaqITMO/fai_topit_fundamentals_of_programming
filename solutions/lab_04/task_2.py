from typing import Iterator


class StepRangeIterator:
    """Итератор для обхода последовательности StepRange."""

    def __init__(self, start: int, stop: int, step: int) -> None:
        self._current = start
        self._stop = stop
        self._step = step

    def __iter__(self) -> "StepRangeIterator":
        return self

    def __next__(self) -> int:
        if (self._step > 0 and self._current >= self._stop) or (
            self._step < 0 and self._current <= self._stop
        ):
            raise StopIteration
        value = self._current
        self._current += self._step
        return value


class StepRange:
    """Последовательность целых чисел с произвольным ненулевым шагом."""

    def __init__(self, start: int, stop: int, step: int = 1) -> None:
        if step == 0:
            raise ValueError("Шаг (step) не может быть равен нулю.")
        self.start = start
        self.stop = stop
        self.step = step

    def __iter__(self) -> Iterator[int]:
        return StepRangeIterator(self.start, self.stop, self.step)

    def __len__(self) -> int:
        if self.step > 0 and self.start < self.stop:
            return (self.stop - self.start - 1) // self.step + 1
        if self.step < 0 and self.start > self.stop:
            return (self.start - self.stop - 1) // (-self.step) + 1
        return 0

    def __contains__(self, item: object) -> bool:
        if not isinstance(item, int) or isinstance(item, bool):
            return False
        if self.step > 0:
            if not (self.start <= item < self.stop):
                return False
        else:
            if not (self.stop < item <= self.start):
                return False
        return (item - self.start) % self.step == 0

    def __repr__(self) -> str:
        return f"StepRange({self.start}, {self.stop}, {self.step})"


if __name__ == "__main__":
    numbers = StepRange(2, 11, 3)
    print(repr(numbers), "->", list(numbers))

    print("StepRange(0, 5, 1):", list(StepRange(0, 5, 1)))
    print("StepRange(5, 0, -1):", list(StepRange(5, 0, -1)))
    print("StepRange(0, 0, 1):", list(StepRange(0, 0, 1)))
    print("StepRange(0, 5, -1):", list(StepRange(0, 5, -1)))

    try:
        StepRange(0, 5, 0)
    except ValueError as err:
        print("Обработка нулевого шага:", err)

    sr = StepRange(10, 40, 10)
    it1 = iter(sr)
    it2 = iter(sr)
    print("\nНезависимые итераторы:")
    print("next(it1):", next(it1))
    print("next(it1):", next(it1))
    print("next(it2):", next(it2))
    print("next(it1):", next(it1))
    print("next(it2):", next(it2))

    big_range = StepRange(0, 10_000_000, 7)
    target = 9_999_997
    print("\nДлина big_range:", len(big_range))
    print(f"{target} in big_range (O(1)):", target in big_range)
