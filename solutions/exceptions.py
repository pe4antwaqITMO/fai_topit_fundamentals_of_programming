class CourseTrackerError(Exception):
    """Базовое исключение предметной области CourseTracker."""


class ValidationError(CourseTrackerError):
    """Ошибка нарушения инвариантов данных."""


class EntityNotFoundError(CourseTrackerError):
    """Запрошенная сущность не найдена."""


class DuplicateEntityError(CourseTrackerError):
    """Попытка повторной регистрации сущности с существующим ключом."""


class StorageError(CourseTrackerError):
    """Ошибка чтения, записи, импорта или экспорта данных."""
