import os
import re


class ConfigError(Exception):
    pass


class Config:
    def __init__(self, token, admin_ids, card_number, card_holder, price, admin_contact, data_dir):
        self.token = token
        self.admin_ids = admin_ids
        self.card_number = card_number
        self.card_holder = card_holder
        self.price = price
        self.admin_contact = admin_contact
        self.data_dir = data_dir


def _need(name, example):
    v = os.getenv(name, "").strip()
    if not v:
        raise ConfigError("Не задана переменная %s. Пример значения: %s" % (name, example))
    return v


def load_config(env=None):
    if env is not None:
        old = dict(os.environ)
        os.environ.clear()
        os.environ.update(env)
    try:
        return _load()
    finally:
        if env is not None:
            os.environ.clear()
            os.environ.update(old)


def _load():
    token = _need("BOT_TOKEN", "1234567890:AAH... (из @BotFather)")
    if not re.match(r"^\d{6,}:[A-Za-z0-9_-]{30,}$", token) or "Example" in token:
        raise ConfigError("BOT_TOKEN выглядит неверно. Возьмите настоящий токен у @BotFather (вид: цифры:буквы). Пример-заглушка не подходит.")
    raw = _need("ADMIN_IDS", "123456789 (ваш числовой id; узнайте командой /myid у бота)")
    try:
        admin_ids = [int(x) for x in re.split(r"[,\s]+", raw) if x]
    except ValueError:
        raise ConfigError("ADMIN_IDS должен содержать только числа через запятую, например 123456789,987654321")
    if not admin_ids:
        raise ConfigError("ADMIN_IDS пустой. Укажите хотя бы один числовой id.")
    card = _need("CARD_NUMBER", "8600 1234 5678 9012")
    digits = re.sub(r"\D", "", card)
    if len(digits) != 16:
        raise ConfigError("CARD_NUMBER должен содержать 16 цифр (Uzcard или Humo). Сейчас: %d цифр." % len(digits))
    if digits in ("8600123456789012", "9860123456789012"):
        raise ConfigError("CARD_NUMBER похож на пример-заглушку. Укажите номер вашей карты.")
    holder = _need("CARD_HOLDER", "IVANOV IVAN")
    try:
        price = int(os.getenv("PRICE", "200000").strip())
    except ValueError:
        raise ConfigError("PRICE должен быть числом в сумах, например 200000")
    if price <= 0:
        raise ConfigError("PRICE должен быть больше нуля.")
    contact = os.getenv("ADMIN_CONTACT", "").strip().lstrip("@")
    data_dir = os.getenv("DATA_DIR", "./data").strip() or "./data"
    return Config(token, admin_ids, " ".join(digits[i:i + 4] for i in range(0, 16, 4)),
                  holder, price, contact, data_dir)
