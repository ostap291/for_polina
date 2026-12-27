from __future__ import annotations

import asyncio
import calendar
import json
import logging
import os
import random
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

from aiohttp import web
from aiogram import Bot, Dispatcher, F, Router
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import (
    BotCommand,
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    InlineQuery,
    InlineQueryResultArticle,
    InputTextMessageContent,
    Message,
    WebAppInfo,
)
from dotenv import load_dotenv

try:
    from zoneinfo import ZoneInfo
except ImportError:  # pragma: no cover
    ZoneInfo = None  # type: ignore[assignment]

try:
    import redis.asyncio as aioredis
except ImportError:  # pragma: no cover
    aioredis = None  # type: ignore[assignment]

LOGGER = logging.getLogger(__name__)

TOGETHER_SINCE = date(2026, 6, 20)
STATE_FILE = Path(os.getenv("BOT_STATE_PATH", "bot_state.json"))
REDIS_STATE_KEY = "polya_bot:state:v2"
MAX_NOTES = 50

MESSAGE_TEXT = "щось важливе 🤍"
BUTTON_TEXT = "відкрити"

BOT_USERNAME_CACHE: Optional[str] = None

COMPLIMENTS: List[str] = [
    "твої очі прекрасні",
    "твоє волосся ідеальне",
    "твоя усмішка найгарніша",
    "твоє личко наймиліше",
    "твій характер найсмішніший",
    "твій дотик найприємніший",
    "ти мені найважливіша",
    "твоя фігура неземна",
    "твій голос заспокоює найкраще",
    "твій сміх наймиліший у світі",
    "твої обійми найтепліші",
    "поруч із тобою завжди спокійно",
    "ти найніжніша любіма",
    "з тобою навіть мовчати кайфово",
    "ти робиш кожен мій день кращим",
    "твоя доброта неймовірна",
    "ти найгарніша навіть коли сонна",
    "обожнюю, як ти дивишся на мене",
    "ти моє улюблене кошеня",
    "з тобою хочеться ділитись усім",
    "твої руки дуже ніжні",
    "ти пахнеш найкраще у світі",
    "мені з тобою нереально пощастило",
    "твоя щирість підкорює щоразу",
    "ти найсолодша кіцюня",
    "обожнюю твої жарти і настрій",
    "ти виглядаєш неймовірно в будь-чому",
    "коли ти поруч, усе стає на свої місця",
    "ти моя найкраща підтримка",
    "твоє тепло відчувається навіть на відстані",
    "ти дуже особлива, поля",
    "люблю кожну дрібничку в тобі",
    "ти наймиліша, коли смієшся",
    "ти красуня, на яку хочеться дивитись вічно",
    "з тобою я найщасливіший",
    "ти моя любіма і єдина",
]

OPEN_WHEN_ITEMS: Dict[str, Tuple[str, str]] = {
    "miss": (
        "коли сумуєш",
        "кошеня, якщо зараз сумуєш, просто згадай, що я дуже сильно тебе люблю і теж за тобою скучаю. "
        "скоро обійму тебе міцно 🤍",
    ),
    "tired": (
        "коли втомилась",
        "любіма, не муч себе сьогодні, трохи відпочинь і відклади все зайве. "
        "ти в мене велика молодець, я завжди поруч 🌙",
    ),
    "sleep": (
        "коли не можеш заснути",
        "кіцюня, не крути зайві думки в голові, просто лягай зручніше і уяви, що я поруч. "
        "солодких снів, красуня ✨",
    ),
    "smile": (
        "коли хочеш усміхнутись",
        "поля, просто хотів нагадати, що в тебе найгарніша усмішка і ти мені найважливіша. "
        "усміхнись прямо зараз 🤍",
    ),
    "cat": (
        "коли потрібен котик",
        "  /\\_/\\\n"
        " ( ^.^ )  мур\n"
        "  > 🤍 <\n\n"
        "маленький котик для моєї кіцюні, щоб стало трохи тепліше 🐾",
    ),
}

MOOD_ITEMS: Dict[str, Tuple[str, str, str]] = {
    "miss": (
        "сумую за тобою 🤍",
        "передав йому, що ти сумуєш - він уже думає про тебе 🤍",
        "сумує за тобою 🤍",
    ),
    "arms": (
        "хочу на ручки 🐾",
        "заявку «на ручки» прийнято без черги, кошеня 🐾",
        "хоче на ручки 🐾",
    ),
    "tired": (
        "втомилась 🌙",
        "обіймаю тебе подумки, любіма. відпочинь хоч трохи, я вже повідомив його 🌙",
        "втомилась - потрібна твоя підтримка 🌙",
    ),
    "treat": (
        "хочу смачненьке 🍓",
        "терміновий сигнал про смачненьке відправлено 🍓",
        "хоче щось смачненьке 🍓",
    ),
    "hugs": (
        "обійми терміново 🫂",
        "сигнал про термінові обійми вже летить до нього 🫂",
        "терміново потребує обіймів 🫂",
    ),
    "happy": (
        "гарний настрій ✨",
        "як класно! нехай цей чудовий настрій тримається весь день, красуня ✨",
        "у чудовому настрої й передає привіт ✨",
    ),
    "sleepy": (
        "хочу спати 😴",
        "лягай хоч ненадовго відпочити, сонячне кошеня 😴",
        "дуже хоче спати 😴",
    ),
    "bored": (
        "нудно 🫧",
        "сигнал полетів - зараз щось придумаємо, щоб не було нудно 🫧",
        "їй нудно - терміново розважити 🫧",
    ),
    "anxious": (
        "тривожно 🌧",
        "дихай спокійно, любіма, ти не сама. я вже передав йому, щоб підтримав тебе 🤍",
        "їй тривожно - напиши і заспокой її 🌧",
    ),
    "angry": (
        "злюсь 😤",
        "усі, хто тебе розізлив, автоматично не праві. передав йому сигнал 😤",
        "злиться - обережно, але з обіймами 😤",
    ),
    "cry": (
        "хочу поплакати 🥺",
        "кошеня, міцно тебе обіймаю. я вже покликав його до тебе 🤍",
        "хоче поплакати - терміново підтримай її 🥺",
    ),
    "walk": (
        "хочу гуляти 🌿",
        "чудова ідея! передав йому натяк на прогулянку 🌿",
        "хоче піти погуляти 🌿",
    ),
    "inlove": (
        "закохана 🤍",
        "він точно тане прямо зараз, любіма 🤍",
        "у закоханому настрої і дуже тебе любить 🤍",
    ),
    "proud": (
        "пишаюсь собою ✨",
        "ти розумничка, красуня! передав йому, щоб теж похвалив тебе ✨",
        "пишається собою - обов'язково похвали її ✨",
    ),
}

ACTION_ITEMS: Dict[str, Tuple[str, str, str]] = {
    "eat": (
        "їм 🍓",
        "смачного, кошеня 🍓 передав йому!",
        "зараз їсть 🍓",
    ),
    "walk": (
        "гуляю 🌿",
        "гарної прогулянки, красуня 🌿 передав йому!",
        "зараз гуляє 🌿",
    ),
    "study": (
        "вчусь / зайнята 📚",
        "успіхів, любіма, ти все зможеш 📚 передав йому!",
        "зараз вчиться / зайнята справами 📚",
    ),
    "watch": (
        "дивлюсь щось 🎬",
        "приємного перегляду, кіцюня 🎬 передав йому!",
        "зараз щось дивиться 🎬",
    ),
    "road": (
        "в дорозі 🚌",
        "щасливої дороги, бережи себе 🤍 передав йому!",
        "зараз у дорозі 🚌",
    ),
    "rest": (
        "відпочиваю 🛋",
        "заслужений відпочинок, кошеня 🛋 передав йому!",
        "зараз відпочиває 🛋",
    ),
    "sleep": (
        "лягаю спати 🌙",
        "солодких снів, любіма 🌙 передав йому!",
        "лягає спати 🌙",
    ),
    "ready": (
        "збираюсь ✨",
        "ти і так найкрасивіша, поля ✨ передав йому!",
        "зараз збирається ✨",
    ),
}


class BotForm(StatesGroup):
    waiting_note = State()
    waiting_custom_action = State()
    waiting_custom_mood = State()


class StateStore:
    """Зберігає стан у Upstash Redis (якщо задано REDIS_URL) або в локальному JSON."""

    def __init__(self) -> None:
        self._redis: Any = None
        self._redis_url: str = ""

    async def connect(self) -> None:
        self._redis_url = os.getenv("REDIS_URL", "").strip()
        if not self._redis_url:
            LOGGER.info("REDIS_URL не задано - використовую локальний файл %s", STATE_FILE)
            return
        if aioredis is None:
            LOGGER.warning("Пакет redis не встановлено - використовую локальний файл %s", STATE_FILE)
            return
        try:
            client = aioredis.from_url(
                self._redis_url,
                decode_responses=True,
                socket_connect_timeout=5,
                socket_timeout=5,
            )
            await client.ping()
            self._redis = client
            LOGGER.info("Підключено до Upstash Redis для постійного збереження стану")
        except Exception as exc:
            LOGGER.warning("Не вдалося підключитись до Redis (%s) - fallback на %s", exc, STATE_FILE)
            self._redis = None

    async def close(self) -> None:
        if self._redis is not None:
            try:
                await self._redis.aclose()
            except Exception:
                pass
            self._redis = None

    @staticmethod
    def _normalize(data: Any) -> Dict[str, Any]:
        if not isinstance(data, dict):
            data = {}
        subs = data.get("subscribers", [])
        if not isinstance(subs, list):
            subs = []
        notes = data.get("notes", [])
        if not isinstance(notes, list):
            notes = []
        next_id = data.get("next_note_id", 1)
        if not isinstance(next_id, int) or next_id < 1:
            next_id = max((int(n.get("id", 0)) for n in notes if isinstance(n, dict)), default=0) + 1
        return {
            "subscribers": sorted(set(int(x) for x in subs if isinstance(x, int))),
            "last_sent_month": str(data.get("last_sent_month", "")),
            "notes": [n for n in notes if isinstance(n, dict) and n.get("text")],
            "next_note_id": next_id,
        }

    def _load_local(self) -> Dict[str, Any]:
        if not STATE_FILE.exists():
            return self._normalize({})
        try:
            return self._normalize(json.loads(STATE_FILE.read_text(encoding="utf-8")))
        except Exception as exc:
            LOGGER.warning("Помилка читання %s: %s", STATE_FILE, exc)
            return self._normalize({})

    def _save_local(self, state: Dict[str, Any]) -> None:
        try:
            STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
            STATE_FILE.write_text(
                json.dumps(state, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
        except Exception as exc:
            LOGGER.warning("Помилка запису %s: %s", STATE_FILE, exc)

    async def load(self) -> Dict[str, Any]:
        if self._redis is not None:
            try:
                raw = await self._redis.get(REDIS_STATE_KEY)
                if raw:
                    return self._normalize(json.loads(raw))
                return self._normalize({})
            except Exception as exc:
                LOGGER.warning("Помилка читання з Redis (%s) - fallback на локальний файл", exc)
        return self._load_local()

    async def save(self, state: Dict[str, Any]) -> None:
        clean = self._normalize(state)
        if self._redis is not None:
            try:
                await self._redis.set(REDIS_STATE_KEY, json.dumps(clean, ensure_ascii=False))
                return
            except Exception as exc:
                LOGGER.warning("Помилка запису в Redis (%s) - fallback на локальний файл", exc)
        self._save_local(clean)

    async def remember_subscriber(self, chat_id: int) -> None:
        data = await self.load()
        if chat_id not in data["subscribers"]:
            data["subscribers"].append(chat_id)
            await self.save(data)

    async def add_note(self, text: str, author: str) -> Dict[str, Any]:
        data = await self.load()
        note_id = data["next_note_id"]
        note = {
            "id": note_id,
            "text": text.strip()[:300],
            "author": author,
            "created_at": get_kyiv_now().strftime("%d.%m %H:%M"),
        }
        data["notes"].append(note)
        if len(data["notes"]) > MAX_NOTES:
            data["notes"] = data["notes"][-MAX_NOTES:]
        data["next_note_id"] = note_id + 1
        await self.save(data)
        return note

    async def delete_note(self, note_id: int) -> bool:
        data = await self.load()
        before = len(data["notes"])
        data["notes"] = [n for n in data["notes"] if int(n.get("id", -1)) != note_id]
        if len(data["notes"]) == before:
            return False
        await self.save(data)
        return True


store = StateStore()
router = Router()
compliment_decks: Dict[int, List[str]] = {}
last_compliment_by_chat: Dict[int, str] = {}


def get_kyiv_tz():
    if ZoneInfo is not None:
        try:
            return ZoneInfo("Europe/Kyiv")
        except Exception:
            pass
    return timezone(timedelta(hours=2))


def get_kyiv_now() -> datetime:
    return datetime.now(get_kyiv_tz())


def get_required_env(name: str) -> str:
    value = os.getenv(name, "").strip()
    if not value:
        raise RuntimeError(
            f"Не задано обов'язкову змінну оточення {name}. Перевір файл .env."
        )
    return value


def get_optional_int_env(name: str) -> Optional[int]:
    raw = os.getenv(name, "").strip()
    if not raw:
        return None
    try:
        return int(raw)
    except ValueError:
        LOGGER.warning("Некоректне числове значення для %s: %r", name, raw)
        return None


def get_web_app_urls() -> Tuple[str, str]:
    base = get_required_env("WEB_APP_URL").rstrip("/")
    return f"{base}/", f"{base}/cat.html"


def plural_uk(n: int, one: str, few: str, many: str) -> str:
    n_abs = abs(n)
    mod100 = n_abs % 100
    mod10 = n_abs % 10
    if 11 <= mod100 <= 14:
        return many
    if mod10 == 1:
        return one
    if 2 <= mod10 <= 4:
        return few
    return many


def calc_months_and_days(start: date, today: date) -> Tuple[int, int]:
    if today <= start:
        return 0, 0
    months = (today.year - start.year) * 12 + (today.month - start.month)
    if today.day < start.day:
        months -= 1

    total_m = (start.month - 1) + months
    anchor_year = start.year + total_m // 12
    anchor_month = total_m % 12 + 1
    anchor_day = min(start.day, calendar.monthrange(anchor_year, anchor_month)[1])
    anchor = date(anchor_year, anchor_month, anchor_day)
    rem_days = (today - anchor).days
    return months, max(0, rem_days)


def days_until_next_20th(today: date) -> int:
    if today.day == 20:
        return 0
    if today.day < 20:
        target = date(today.year, today.month, 20)
    else:
        next_month = today.month + 1
        next_year = today.year
        if next_month > 12:
            next_month = 1
            next_year += 1
        target = date(next_year, next_month, 20)
    return (target - today).days


def format_together_text(today: Optional[date] = None) -> str:
    current = today or get_kyiv_now().date()
    total_days = max(0, (current - TOGETHER_SINCE).days)
    months, rem_days = calc_months_and_days(TOGETHER_SINCE, current)

    day_word = plural_uk(total_days, "день", "дні", "днів")
    lines = [
        "🤍 наша статистика від 20.06.2026:",
        f"- разом уже {total_days} {day_word}",
    ]

    if months > 0:
        month_word = plural_uk(months, "місяць", "місяці", "місяців")
        if rem_days > 0:
            rem_word = plural_uk(rem_days, "день", "дні", "днів")
            lines.append(f"- це {months} {month_word} і {rem_days} {rem_word}")
        else:
            lines.append(f"- рівно {months} {month_word} сьогодні ✨")

    to_20 = days_until_next_20th(current)
    if to_20 == 0:
        lines.append("- сьогодні наше 20-те число 🤍")
    else:
        to_word = plural_uk(to_20, "день", "дні", "днів")
        lines.append(f"- до наступного 20-го числа: {to_20} {to_word}")

    return "\n".join(lines)


def build_monthly_celebration_text(today: date) -> Optional[str]:
    if today.day != 20 or today <= TOGETHER_SINCE:
        return None
    months, _ = calc_months_and_days(TOGETHER_SINCE, today)
    if months < 1:
        return None

    total_days = (today - TOGETHER_SINCE).days
    day_word = plural_uk(total_days, "день", "дні", "днів")

    if today.month == TOGETHER_SINCE.month and months % 12 == 0:
        years = months // 12
        year_word = plural_uk(years, "рік", "роки", "років")
        return (
            f"з нашою річницею, полічка 🤍\n\n"
            f"сьогодні вже {years} {year_word} ({total_days} {day_word}) разом від 20.06.2026.\n"
            f"дякую тобі за кожну мить, любіма ✨"
        )

    month_word = plural_uk(months, "місяць", "місяці", "місяців")
    return (
        f"з нашим 20-м числом, кошеня 🤍\n\n"
        f"сьогодні вже {months} {month_word} разом ({total_days} {day_word} від 20.06.2026).\n"
        f"люблю тебе ще сильніше, любіма ✨"
    )


def pick_compliment(chat_id: int) -> str:
    deck = compliment_decks.get(chat_id)
    if not deck:
        deck = COMPLIMENTS.copy()
        random.shuffle(deck)
        prev = last_compliment_by_chat.get(chat_id)
        if prev and len(deck) > 1 and deck[-1] == prev:
            deck[0], deck[-1] = deck[-1], deck[0]
        compliment_decks[chat_id] = deck
    chosen = deck.pop()
    last_compliment_by_chat[chat_id] = chosen
    return chosen


def format_notes_text(notes: List[Dict[str, Any]]) -> str:
    if not notes:
        return "📝 спільні нотатки\n\nпоки порожньо - натисни «додати нотатку», щоб записати першу ідею або думку 🤍"
    lines = ["📝 спільні нотатки:\n"]
    for idx, note in enumerate(notes, start=1):
        author = note.get("author", "")
        created = note.get("created_at", "")
        meta = f" ({author}, {created})" if author and created else ""
        lines.append(f"{idx}. {note['text']}{meta}")
    return "\n".join(lines)


def build_main_menu_keyboard() -> InlineKeyboardMarkup:
    heart_url, cat_url = get_web_app_urls()
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="відкрити серце 🤍", web_app=WebAppInfo(url=heart_url)),
                InlineKeyboardButton(text="зіфірка 🐱", web_app=WebAppInfo(url=cat_url)),
            ],
            [
                InlineKeyboardButton(text="скільки ми разом", callback_data="menu:together"),
                InlineKeyboardButton(text="комплімент ✨", callback_data="menu:compliment"),
            ],
            [
                InlineKeyboardButton(text="відкрий, коли...", callback_data="menu:openwhen"),
                InlineKeyboardButton(text="мій настрій 🐾", callback_data="menu:mood"),
            ],
            [
                InlineKeyboardButton(text="що я роблю 🫧", callback_data="menu:action"),
                InlineKeyboardButton(text="нотатки 📝", callback_data="menu:notes"),
            ],
        ]
    )


def build_compliment_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="ще комплімент ✨", callback_data="menu:compliment")],
            [InlineKeyboardButton(text="назад у меню", callback_data="menu:home")],
        ]
    )


def build_openwhen_keyboard() -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton(text=title, callback_data=f"openwhen:{key}")]
        for key, (title, _) in OPEN_WHEN_ITEMS.items()
    ]
    rows.append([InlineKeyboardButton(text="назад у меню", callback_data="menu:home")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def build_openwhen_detail_keyboard() -> InlineKeyboardMarkup:
    heart_url, _ = get_web_app_urls()
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="відкрити серце 🤍", web_app=WebAppInfo(url=heart_url))],
            [
                InlineKeyboardButton(text="інші конверти", callback_data="menu:openwhen"),
                InlineKeyboardButton(text="у меню", callback_data="menu:home"),
            ],
        ]
    )


def build_mood_keyboard() -> InlineKeyboardMarkup:
    items = list(MOOD_ITEMS.items())
    rows: List[List[InlineKeyboardButton]] = []
    for idx in range(0, len(items), 2):
        chunk = items[idx : idx + 2]
        rows.append(
            [
                InlineKeyboardButton(text=label, callback_data=f"mood:{key}")
                for key, (label, _, _) in chunk
            ]
        )
    rows.append([InlineKeyboardButton(text="написати своє ✍️", callback_data="mood:custom")])
    rows.append([InlineKeyboardButton(text="назад у меню", callback_data="menu:home")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def build_action_keyboard() -> InlineKeyboardMarkup:
    items = list(ACTION_ITEMS.items())
    rows: List[List[InlineKeyboardButton]] = []
    for idx in range(0, len(items), 2):
        chunk = items[idx : idx + 2]
        rows.append(
            [
                InlineKeyboardButton(text=label, callback_data=f"action:{key}")
                for key, (label, _, _) in chunk
            ]
        )
    rows.append([InlineKeyboardButton(text="написати своє ✍️", callback_data="action:custom")])
    rows.append([InlineKeyboardButton(text="назад у меню", callback_data="menu:home")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def build_notes_keyboard(notes: List[Dict[str, Any]]) -> InlineKeyboardMarkup:
    rows: List[List[InlineKeyboardButton]] = [
        [InlineKeyboardButton(text="додати нотатку ✍️", callback_data="notes:add")]
    ]
    if notes:
        rows.append([InlineKeyboardButton(text="видалити нотатку 🗑", callback_data="notes:delete_menu")])
    rows.append([InlineKeyboardButton(text="назад у меню", callback_data="menu:home")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def build_notes_delete_keyboard(notes: List[Dict[str, Any]]) -> InlineKeyboardMarkup:
    rows: List[List[InlineKeyboardButton]] = []
    for idx, note in enumerate(notes, start=1):
        preview = note["text"][:26] + ("..." if len(note["text"]) > 26 else "")
        rows.append(
            [
                InlineKeyboardButton(
                    text=f"× {idx}. {preview}",
                    callback_data=f"notes:del:{note['id']}",
                )
            ]
        )
    rows.append([InlineKeyboardButton(text="назад до нотаток", callback_data="menu:notes")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def build_cancel_keyboard(back_cb: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text="скасувати", callback_data=back_cb)]]
    )


def build_back_keyboard() -> InlineKeyboardMarkup:
    heart_url, cat_url = get_web_app_urls()
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="відкрити серце 🤍", web_app=WebAppInfo(url=heart_url)),
                InlineKeyboardButton(text="зіфірка 🐱", web_app=WebAppInfo(url=cat_url)),
            ],
            [InlineKeyboardButton(text="назад у меню", callback_data="menu:home")],
        ]
    )


async def notify_owner(bot: Bot, from_user_id: int, sender_label: str, text: str) -> None:
    owner_chat_id = get_optional_int_env("OWNER_CHAT_ID")
    if owner_chat_id is None or owner_chat_id == from_user_id:
        return
    try:
        await bot.send_message(owner_chat_id, f"{sender_label}\n{text}")
    except Exception as exc:
        LOGGER.warning("Не вдалося надіслати сповіщення OWNER_CHAT_ID: %s", exc)


def format_sender_name(user: Any) -> str:
    name = (getattr(user, "first_name", None) or "Полічка").strip()
    username = getattr(user, "username", None)
    return f"{name} (@{username})" if username else name


async def safe_edit_or_send(
    callback: CallbackQuery,
    text: str,
    reply_markup: InlineKeyboardMarkup,
) -> None:
    if callback.message is None:
        return
    try:
        await callback.message.edit_text(text, reply_markup=reply_markup)
    except TelegramBadRequest as exc:
        if "message is not modified" not in str(exc).lower():
            await callback.message.answer(text, reply_markup=reply_markup)


@router.message(CommandStart())
async def handle_start(message: Message, state: FSMContext) -> None:
    await state.clear()
    await store.remember_subscriber(message.chat.id)
    await message.answer(MESSAGE_TEXT, reply_markup=build_main_menu_keyboard())


@router.message(Command("compliment"))
async def handle_compliment_cmd(message: Message, state: FSMContext) -> None:
    await state.clear()
    await store.remember_subscriber(message.chat.id)
    await message.answer(
        pick_compliment(message.chat.id),
        reply_markup=build_compliment_keyboard(),
    )


@router.message(Command("together"))
async def handle_together_cmd(message: Message, state: FSMContext) -> None:
    await state.clear()
    await store.remember_subscriber(message.chat.id)
    await message.answer(
        format_together_text(),
        reply_markup=build_back_keyboard(),
    )


@router.message(Command("openwhen"))
async def handle_openwhen_cmd(message: Message, state: FSMContext) -> None:
    await state.clear()
    await store.remember_subscriber(message.chat.id)
    await message.answer(
        "обери конверт, який хочеш відкрити 💌",
        reply_markup=build_openwhen_keyboard(),
    )


@router.message(Command("mood"))
async def handle_mood_cmd(message: Message, state: FSMContext) -> None:
    await state.clear()
    await store.remember_subscriber(message.chat.id)
    await message.answer(
        "як ти зараз почуваєшся, кошеня? обери або напиши своє 🐾",
        reply_markup=build_mood_keyboard(),
    )


@router.message(Command("action"))
async def handle_action_cmd(message: Message, state: FSMContext) -> None:
    await state.clear()
    await store.remember_subscriber(message.chat.id)
    await message.answer(
        "чим ти зараз займаєшся, любіма? обери або напиши своє 🫧",
        reply_markup=build_action_keyboard(),
    )


@router.message(Command("notes"))
async def handle_notes_cmd(message: Message, state: FSMContext) -> None:
    await state.clear()
    await store.remember_subscriber(message.chat.id)
    data = await store.load()
    notes = data["notes"]
    await message.answer(
        format_notes_text(notes),
        reply_markup=build_notes_keyboard(notes),
    )


@router.message(Command("myid"))
async def handle_myid_cmd(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer(f"твій chat_id: {message.chat.id}")


# FSM text handlers for shared notes & custom actions
@router.message(BotForm.waiting_note)
async def process_new_note(message: Message, state: FSMContext, bot: Bot) -> None:
    text = (message.text or "").strip()
    if not text:
        await message.answer(
            "надішли, будь ласка, звичайний текст для нотатки 📝",
            reply_markup=build_cancel_keyboard("menu:notes"),
        )
        return

    await state.clear()
    author = (message.from_user.first_name if message.from_user else "Поля") or "Поля"
    note = await store.add_note(text, author)
    data = await store.load()
    notes = data["notes"]

    await message.answer(
        f"зберіг нотатку 🤍\n\n{format_notes_text(notes)}",
        reply_markup=build_notes_keyboard(notes),
    )

    if message.from_user is not None:
        await notify_owner(
            bot,
            message.from_user.id,
            f"📝 Нова спільна нотатка від {format_sender_name(message.from_user)}:",
            note["text"],
        )


@router.message(BotForm.waiting_custom_action)
async def process_custom_action(message: Message, state: FSMContext, bot: Bot) -> None:
    text = (message.text or "").strip()
    if not text:
        await message.answer(
            "напиши текстом, чим ти зараз займаєшся ✍️",
            reply_markup=build_cancel_keyboard("menu:action"),
        )
        return

    await state.clear()
    short_text = text[:300]
    await message.answer(
        f"передав йому, що ти зараз:\n«{short_text}» 🤍",
        reply_markup=build_back_keyboard(),
    )

    if message.from_user is not None:
        await notify_owner(
            bot,
            message.from_user.id,
            f"🫧 {format_sender_name(message.from_user)} зараз робить:",
            short_text,
        )


@router.message(BotForm.waiting_custom_mood)
async def process_custom_mood(message: Message, state: FSMContext, bot: Bot) -> None:
    text = (message.text or "").strip()
    if not text:
        await message.answer(
            "напиши текстом, який у тебе зараз настрій ✍️",
            reply_markup=build_cancel_keyboard("menu:mood"),
        )
        return

    await state.clear()
    short_text = text[:300]
    await message.answer(
        f"передав йому твій настрій:\n«{short_text}» 🤍",
        reply_markup=build_back_keyboard(),
    )

    if message.from_user is not None:
        await notify_owner(
            bot,
            message.from_user.id,
            f"🐾 Настрій від {format_sender_name(message.from_user)}:",
            short_text,
        )


# Callbacks
@router.callback_query(F.data == "menu:home")
async def cb_menu_home(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await safe_edit_or_send(callback, MESSAGE_TEXT, build_main_menu_keyboard())
    await callback.answer()


@router.callback_query(F.data == "menu:together")
async def cb_menu_together(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await safe_edit_or_send(callback, format_together_text(), build_back_keyboard())
    await callback.answer()


@router.callback_query(F.data == "menu:compliment")
async def cb_menu_compliment(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    chat_id = callback.message.chat.id if callback.message else callback.from_user.id
    await safe_edit_or_send(
        callback,
        pick_compliment(chat_id),
        build_compliment_keyboard(),
    )
    await callback.answer()


@router.callback_query(F.data == "menu:openwhen")
async def cb_menu_openwhen(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await safe_edit_or_send(
        callback,
        "обери конверт, який хочеш відкрити 💌",
        build_openwhen_keyboard(),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("openwhen:"))
async def cb_openwhen_item(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    key = (callback.data or "").split(":", 1)[1]
    item = OPEN_WHEN_ITEMS.get(key)
    if not item:
        await callback.answer("конверт не знайдено", show_alert=False)
        return
    title, body = item
    await safe_edit_or_send(
        callback,
        f"💌 відкрий, {title}\n\n{body}",
        build_openwhen_detail_keyboard(),
    )
    await callback.answer()


@router.callback_query(F.data == "menu:mood")
async def cb_menu_mood(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await safe_edit_or_send(
        callback,
        "як ти зараз почуваєшся, кошеня? обери або напиши своє 🐾",
        build_mood_keyboard(),
    )
    await callback.answer()


@router.callback_query(F.data == "mood:custom")
async def cb_mood_custom(callback: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(BotForm.waiting_custom_mood)
    await safe_edit_or_send(
        callback,
        "напиши одним повідомленням, який у тебе зараз настрій, кошеня ✍️",
        build_cancel_keyboard("menu:mood"),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("mood:"))
async def cb_mood_item(callback: CallbackQuery, state: FSMContext, bot: Bot) -> None:
    await state.clear()
    key = (callback.data or "").split(":", 1)[1]
    item = MOOD_ITEMS.get(key)
    if not item:
        await callback.answer("настрій не знайдено", show_alert=False)
        return

    _, reply_for_her, owner_note = item
    await safe_edit_or_send(callback, reply_for_her, build_back_keyboard())
    await callback.answer("сигнал відправлено 🤍")

    await notify_owner(
        bot,
        callback.from_user.id,
        f"🐾 Сигнал настрою від {format_sender_name(callback.from_user)}:",
        owner_note,
    )


@router.callback_query(F.data == "menu:action")
async def cb_menu_action(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await safe_edit_or_send(
        callback,
        "чим ти зараз займаєшся, любіма? обери або напиши своє 🫧",
        build_action_keyboard(),
    )
    await callback.answer()


@router.callback_query(F.data == "action:custom")
async def cb_action_custom(callback: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(BotForm.waiting_custom_action)
    await safe_edit_or_send(
        callback,
        "напиши одним повідомленням, що ти зараз робиш, кошеня ✍️",
        build_cancel_keyboard("menu:action"),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("action:"))
async def cb_action_item(callback: CallbackQuery, state: FSMContext, bot: Bot) -> None:
    await state.clear()
    key = (callback.data or "").split(":", 1)[1]
    item = ACTION_ITEMS.get(key)
    if not item:
        await callback.answer("дію не знайдено", show_alert=False)
        return

    _, reply_for_her, owner_note = item
    await safe_edit_or_send(callback, reply_for_her, build_back_keyboard())
    await callback.answer("передано 🤍")

    await notify_owner(
        bot,
        callback.from_user.id,
        f"🫧 {format_sender_name(callback.from_user)}:",
        owner_note,
    )


@router.callback_query(F.data == "menu:notes")
async def cb_menu_notes(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    data = await store.load()
    notes = data["notes"]
    await safe_edit_or_send(
        callback,
        format_notes_text(notes),
        build_notes_keyboard(notes),
    )
    await callback.answer()


@router.callback_query(F.data == "notes:add")
async def cb_notes_add(callback: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(BotForm.waiting_note)
    await safe_edit_or_send(
        callback,
        "напиши текст спільної нотатки одним повідомленням 📝",
        build_cancel_keyboard("menu:notes"),
    )
    await callback.answer()


@router.callback_query(F.data == "notes:delete_menu")
async def cb_notes_delete_menu(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    data = await store.load()
    notes = data["notes"]
    if not notes:
        await safe_edit_or_send(
            callback,
            format_notes_text(notes),
            build_notes_keyboard(notes),
        )
        await callback.answer("нотаток немає")
        return

    await safe_edit_or_send(
        callback,
        "натисни на нотатку, яку хочеш видалити 🗑",
        build_notes_delete_keyboard(notes),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("notes:del:"))
async def cb_notes_del(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    raw_id = (callback.data or "").split(":", 2)[2]
    try:
        note_id = int(raw_id)
    except ValueError:
        await callback.answer("помилка")
        return

    deleted = await store.delete_note(note_id)
    data = await store.load()
    notes = data["notes"]
    await safe_edit_or_send(
        callback,
        format_notes_text(notes),
        build_notes_keyboard(notes),
    )
    await callback.answer("видалено" if deleted else "уже видалено")


@router.inline_query()
async def handle_inline_query(inline_query: InlineQuery, bot: Bot) -> None:
    global BOT_USERNAME_CACHE

    mini_app_link = get_required_env("MINI_APP_LINK")
    web_app_base = get_required_env("WEB_APP_URL").rstrip("/")

    if not BOT_USERNAME_CACHE:
        me = await bot.get_me()
        BOT_USERNAME_CACHE = me.username

    bot_surprises_url = (
        f"https://t.me/{BOT_USERNAME_CACHE}?start=surprises"
        if BOT_USERNAME_CACHE
        else mini_app_link
    )

    cards = [
        (
            "card_important",
            "щось важливе 🤍",
            "надіслати інтерактивне серце у чат",
            "щось важливе 🤍",
            "icons/heart.png",
            BUTTON_TEXT,
            mini_app_link,
        ),
        (
            "card_surprises",
            "ще сюрпризи 🐾",
            "зіфірка, компліменти, нотатки, конверти і настрій",
            "ще сюрпризи 🐾",
            "icons/moon.png",
            "відкрити 🐾",
            bot_surprises_url,
        ),
    ]

    query_text = (inline_query.query or "").strip().lower()
    matched = [
        card
        for card in cards
        if not query_text
        or query_text in card[1].lower()
        or query_text in card[2].lower()
    ]
    if not matched:
        matched = cards

    results: List[InlineQueryResultArticle] = [
        InlineQueryResultArticle(
            id=card_id,
            title=title,
            description=description,
            thumbnail_url=f"{web_app_base}/{icon_path}",
            thumbnail_width=256,
            thumbnail_height=256,
            input_message_content=InputTextMessageContent(
                message_text=message_text,
            ),
            reply_markup=InlineKeyboardMarkup(
                inline_keyboard=[
                    [
                        InlineKeyboardButton(
                            text=btn_text,
                            url=target_url,
                        )
                    ]
                ]
            ),
        )
        for card_id, title, description, message_text, icon_path, btn_text, target_url in matched
    ]

    await inline_query.answer(results, cache_time=5, is_personal=True)


async def monthly_anniversary_loop(bot: Bot) -> None:
    """Надсилає тепле привітання лише 20-го числа кожного місяця о 10:00 за Києвом."""
    while True:
        try:
            now = get_kyiv_now()
            month_key = f"{now.year:04d}-{now.month:02d}"
            if now.day == 20 and now.hour >= 10:
                state_data = await store.load()
                if state_data.get("last_sent_month") != month_key:
                    celebration = build_monthly_celebration_text(now.date())
                    if celebration:
                        recipients: Set[int] = set(state_data["subscribers"])
                        target_id = get_optional_int_env("TARGET_CHAT_ID")
                        if target_id is not None:
                            recipients.add(target_id)

                        if recipients:
                            heart_url, _ = get_web_app_urls()
                            kb = InlineKeyboardMarkup(
                                inline_keyboard=[
                                    [
                                        InlineKeyboardButton(
                                            text=f"{BUTTON_TEXT} 🤍",
                                            web_app=WebAppInfo(url=heart_url),
                                        )
                                    ]
                                ]
                            )
                            sent_any = False
                            for chat_id in sorted(recipients):
                                try:
                                    await bot.send_message(
                                        chat_id,
                                        celebration,
                                        reply_markup=kb,
                                    )
                                    sent_any = True
                                except (TelegramForbiddenError, TelegramBadRequest) as exc:
                                    LOGGER.warning("Не вдалося надіслати 20-го числа у чат %s: %s", chat_id, exc)
                                except Exception as exc:
                                    LOGGER.warning("Помилка розсилки 20-го числа (%s): %s", chat_id, exc)
                            if sent_any:
                                state_data["last_sent_month"] = month_key
                                await store.save(state_data)
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            LOGGER.exception("Помилка у monthly_anniversary_loop: %s", exc)

        await asyncio.sleep(900)


async def start_healthcheck_server() -> Optional[web.AppRunner]:
    port_raw = os.getenv("PORT", "").strip()
    if not port_raw:
        return None
    try:
        port = int(port_raw)
    except ValueError:
        LOGGER.warning("Некоректний PORT=%r, healthcheck пропущено", port_raw)
        return None

    app = web.Application()

    async def handle_health(_request: web.Request) -> web.Response:
        return web.Response(text="ok")

    app.router.add_get("/", handle_health)
    app.router.add_get("/health", handle_health)

    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "0.0.0.0", port)
    await site.start()
    LOGGER.info("Healthcheck HTTP сервер запущено на 0.0.0.0:%s", port)
    return runner


async def main() -> None:
    load_dotenv()
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s:%(name)s:%(message)s",
    )

    bot_token = get_required_env("BOT_TOKEN")
    get_required_env("MINI_APP_LINK")
    get_required_env("WEB_APP_URL")

    await store.connect()

    bot = Bot(token=bot_token)
    dp = Dispatcher(storage=MemoryStorage())
    dp.include_router(router)

    global BOT_USERNAME_CACHE
    me = await bot.get_me()
    BOT_USERNAME_CACHE = me.username

    await bot.set_my_commands(
        [
            BotCommand(command="start", description="Головне меню"),
            BotCommand(command="compliment", description="Теплий комплімент"),
            BotCommand(command="notes", description="Спільні нотатки"),
            BotCommand(command="action", description="Що я зараз роблю"),
            BotCommand(command="mood", description="Поділитись настроєм"),
            BotCommand(command="openwhen", description="Відкрий, коли..."),
            BotCommand(command="together", description="Скільки ми разом"),
            BotCommand(command="myid", description="Дізнатись свій chat_id"),
        ]
    )

    health_runner = await start_healthcheck_server()
    scheduler_task = asyncio.create_task(monthly_anniversary_loop(bot))

    try:
        await dp.start_polling(bot)
    finally:
        scheduler_task.cancel()
        try:
            await scheduler_task
        except asyncio.CancelledError:
            pass
        if health_runner is not None:
            await health_runner.cleanup()
        await store.close()
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
