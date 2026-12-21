"""Генерация и проверка паролей по корпоративным требованиям."""

from __future__ import annotations

import secrets
import string

UPPER = string.ascii_uppercase
LOWER = string.ascii_lowercase
DIGITS = string.digits
SPECIAL = "!@№#%?*"

MIN_LENGTH = 6
MIN_ALNUM = 6
MAX_LENGTH = 128
MAX_ATTEMPTS = 5000

CATEGORIES = (
    ("upper", UPPER),
    ("lower", LOWER),
    ("digits", DIGITS),
    ("special", SPECIAL),
)


class PasswordError(ValueError):
    """Пароль или параметры генерации не соответствуют требованиям."""


def parse_length(value: str | int) -> int:
    """Разбирает длину пароля, которую задаёт пользователь."""
    try:
        length = int(str(value).strip())
    except (TypeError, ValueError) as exc:
        raise PasswordError("Длина пароля должна быть целым числом.") from exc
    if length < MIN_LENGTH:
        raise PasswordError(
            f"Пароль должен быть не короче {MIN_LENGTH} символов."
        )
    if length > MAX_LENGTH:
        raise PasswordError(
            f"Длина пароля не должна превышать {MAX_LENGTH} символов."
        )
    return length


def _category_flags(password: str) -> dict[str, bool]:
    return {
        "upper": any(ch in UPPER for ch in password),
        "lower": any(ch in LOWER for ch in password),
        "digits": any(ch in DIGITS for ch in password),
        "special": any(ch in SPECIAL for ch in password),
    }


def count_categories(password: str) -> int:
    return sum(_category_flags(password).values())


def count_alnum(password: str) -> int:
    return sum(ch in UPPER or ch in LOWER or ch in DIGITS for ch in password)


def contains_username_run(password: str, login: str, run_length: int = 3) -> bool:
    """True, если в пароле есть 3 и более подряд символа из логина."""
    login_norm = (login or "").casefold()
    password_norm = (password or "").casefold()
    if len(login_norm) < run_length:
        return False
    for index in range(len(login_norm) - run_length + 1):
        chunk = login_norm[index : index + run_length]
        if chunk and chunk in password_norm:
            return True
    return False


def validate_password(password: str, login: str, length: int | None = None) -> None:
    """Проверяет пароль. При нарушении бросает PasswordError."""
    if not password:
        raise PasswordError("Пароль пустой.")
    if length is not None and len(password) != length:
        raise PasswordError("Длина пароля не совпадает с заданной.")
    if len(password) < MIN_LENGTH:
        raise PasswordError(
            f"Пароль должен быть не менее {MIN_LENGTH} символов."
        )
    if count_alnum(password) < MIN_ALNUM:
        raise PasswordError(
            "Пароль должен содержать не менее шести буквенно-цифровых символов."
        )
    if count_categories(password) < 3:
        raise PasswordError(
            "Пароль должен содержать знаки трёх из четырёх категорий символов."
        )
    if contains_username_run(password, login):
        raise PasswordError(
            "Пароль не должен содержать 3 и более подряд символов из имени пользователя."
        )
    allowed = set(UPPER + LOWER + DIGITS + SPECIAL)
    if any(ch not in allowed for ch in password):
        raise PasswordError("Пароль содержит недопустимые символы.")


def _pick_categories(length: int) -> list[str]:
    """Выбирает 3 или 4 категории так, чтобы хватило букв и цифр."""
    max_special = length - MIN_ALNUM
    names = [name for name, _alphabet in CATEGORIES]
    alnum_names = ["upper", "lower", "digits"]

    use_four = max_special >= 1 and secrets.randbelow(2) == 1
    if use_four:
        return names[:]

    # Три категории. Специальные символы допустимы только если остаётся
    # место минимум для шести букв или цифр.
    if max_special >= 1 and secrets.randbelow(2) == 1:
        dropped_alnum = alnum_names[secrets.randbelow(len(alnum_names))]
        chosen = [name for name in names if name != dropped_alnum]
        return chosen

    return alnum_names[:]


def _alphabet_for(category: str) -> str:
    for name, alphabet in CATEGORIES:
        if name == category:
            return alphabet
    raise KeyError(category)


def generate_password(login: str, length: int) -> str:
    """Генерирует пароль заданной длины, удовлетворяющий всем требованиям."""
    length = parse_length(length)
    login = (login or "").strip()
    if not login:
        raise PasswordError("Для генерации пароля нужен логин пользователя.")

    last_error = "Не удалось подобрать пароль."
    for _ in range(MAX_ATTEMPTS):
        categories = _pick_categories(length)
        chars: list[str] = []

        # По одному символу из каждой выбранной категории.
        for category in categories:
            chars.append(secrets.choice(_alphabet_for(category)))

        # Добираем буквы и цифры, пока их не станет не меньше шести.
        alnum_pool = "".join(
            _alphabet_for(category)
            for category in categories
            if category != "special"
        )
        if not alnum_pool:
            alnum_pool = UPPER + LOWER + DIGITS
        while count_alnum("".join(chars)) < MIN_ALNUM:
            if len(chars) >= length:
                break
            chars.append(secrets.choice(alnum_pool))

        # Остаток длины заполняем символами выбранных категорий.
        fill_pool = "".join(_alphabet_for(category) for category in categories)
        # Если специальные уже можно использовать, не даём им вытеснить буквы и цифры.
        while len(chars) < length:
            candidate = secrets.choice(fill_pool)
            # Специальный символ не должен уменьшать число букв и цифр ниже шести.
            if candidate in SPECIAL and count_alnum("".join(chars)) <= MIN_ALNUM:
                chars.append(secrets.choice(alnum_pool))
            else:
                chars.append(candidate)

        # Перемешиваем криптографически стойким способом.
        for i in range(len(chars) - 1, 0, -1):
            j = secrets.randbelow(i + 1)
            chars[i], chars[j] = chars[j], chars[i]

        password = "".join(chars)
        try:
            validate_password(password, login, length)
            return password
        except PasswordError as exc:
            last_error = str(exc)
            continue

    raise PasswordError(
        f"Не удалось сгенерировать пароль для логина «{login}»: {last_error}"
    )
