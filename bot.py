from __future__ import annotations

import asyncio
import calendar
import json
import logging
import os
import random
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

from aiohttp import web
from aiogram import Bot, Dispatcher, F, Router
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError
from aiogram.filters import Command, CommandStart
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

LOGGER = logging.getLogger(__name__)

TOGETHER_SINCE = date(2026, 6, 20)
STATE_FILE = Path(os.getenv("BOT_STATE_PATH", "bot_state.json"))

MESSAGE_TEXT = "щось важливе 🤍"
BUTTON_TEXT = "відкрити"

INLINE_CARDS: List[Tuple[str, str, str, str]] = [
    (
        "card_important",
        "щось важливе 🤍",
        "Надіслати інтерактивне серце у чат",
        "щось важливе 🤍",
    ),
    (
        "card_remind",
        "просто нагадати ✨",
        "Коротке тепле нагадування з кнопкою",
        "просто хотів нагадати, як сильно тебе люблю ✨",
    ),
    (
        "card_mood",
        "для хорошого настрою, кошеня 🌙",
        "Ніжне повідомлення для Полічки",
        "для хорошого настрою, кошеня 🌙",
    ),
    (
        "card_special",
        "особливе повідомлення 💌",
        "Запрошення відкрити секретну сторінку",
        "у мене є для тебе дещо особливе, Полічка 💌",
    ),
]

COMPLIMENTS: List[str] = [
    "Поля, поруч із тобою навіть найзвичайніший день стає теплим і особливим 🤍",
    "Ти неймовірна красуня - і зранку, і ввечері, і коли просто усміхаєшся.",
    "Кошеня, твоя усмішка реально вміє виправити будь-який мій день за секунду.",
    "Любима, дякую тобі за те, яка ти ніжна, справжня і своя.",
    "Кіцюня, я щодня ловлю себе на думці, як сильно мені з тобою пощастило 🤍",
    "Твій сміх - найкращий звук у світі, чесно.",
    "Полічка, ти найзатишніша людина, яку я тільки зустрічав.",
    "Красуня, у тебе такі очі, у яких хочеться губитися знову і знову.",
    "Кошеня, навіть коли ми не поруч, думка про тебе одразу зігріває.",
    "Любима, ти надихаєш мене ставати кращим просто тим, що ти є.",
    "Кіцюня, обіймати тебе - моє найулюбленіше місце на землі 🤍",
    "Поля, ти поєднуєш у собі стільки ніжності й сили, що я щоразу захоплююсь.",
    "Просто нагадування: ти найкрасивіша, наймиліша і дуже-дуже любима.",
    "Кошеня, мені з тобою легко мовчати, сміятися і мріяти про майбутнє.",
    "Полічка, ти моя улюблена людина, мій спокій і моє щастя 🤍",
    "Красуня, не забувай сьогодні хоч на хвилинку усміхнутись - тобі це так пасує.",
]

OPEN_WHEN_ITEMS: Dict[str, Tuple[str, str]] = {
    "miss": (
        "коли сумуєш",
        "Кошеня, якщо ти зараз сумуєш - заплющ очі на секунду й уяви, що я міцно тебе обіймаю. "
        "Я теж дуже за тобою сумую і вже рахую час до нашої зустрічі 🤍",
    ),
    "tired": (
        "коли втомилась",
        "Любима, зроби паузу, видихни й не бери на себе сьогодні зайвого. "
        "Ти і так молодець і встигаєш більше, ніж здається. Можна просто сховатись під плед, а я завжди на твоєму боці 🌙",
    ),
    "sleep": (
        "коли не можеш заснути",
        "Кіцюня, відклади всі тривожні думки на завтра. Уяви тихе нічне небо, теплу ковдру і те, що я поруч. "
        "Спи спокійно, красуня, я оберігаю твій сон ✨",
    ),
    "smile": (
        "коли хочеш усміхнутись",
        "Офіційне повідомлення: за версією мене ти визнана наймилішим кошеням у цьому всесвіті. "
        "Усміхнись прямо зараз - ось так, ідеально 🤍",
    ),
    "cat": (
        "коли потрібен котик",
        "  /\\_/\\\n"
        " ( ^.^ )  мур-мур\n"
        "  > 🤍 <\n\n"
        "Цей кишеньковий котик прийшов нагадати, що ти найкраща Полічка, і передав тобі обійми лапками 🐾",
    ),
}

MOOD_ITEMS: Dict[str, Tuple[str, str, str]] = {
    "miss": (
        "сумую за тобою 🤍",
        "Передав йому, що ти сумуєш - він уже думає про тебе 🤍",
        "сумує за тобою 🤍",
    ),
    "arms": (
        "хочу на ручки 🐾",
        "Заявку «на ручки» прийнято без черги, кошеня 🐾",
        "хоче на ручки 🐾",
    ),
    "tired": (
        "втомилась 🌙",
        "Обіймаю тебе подумки, любима. Відпочинь хоч трохи, я вже повідомив його 🌙",
        "втомилась - потрібна твоя підтримка 🌙",
    ),
    "treat": (
        "хочу смачненьке 🍓",
        "Терміновий сигнал про смачненьке відправлено 🍓",
        "хоче щось смачненьке 🍓",
    ),
    "hugs": (
        "обійми терміново 🫂",
        "Сигнал про термінові обійми вже летить до нього 🫂",
        "терміново потребує обіймів 🫂",
    ),
    "happy": (
        "гарний настрій ✨",
        "Як класно! Нехай цей чудовий настрій тримається весь день, красуня ✨",
        "у чудовому настрої й передає привіт ✨",
    ),
}

router = Router()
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

    # Anchor date: start + months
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
        "🤍 Наша статистика від 20.06.2026:",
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
            f"З нашою річницею, Полічка 🤍\n\n"
            f"Сьогодні вже {years} {year_word} ({total_days} {day_word}) разом від 20.06.2026.\n"
            f"Дякую тобі за кожну мить, кошеня ✨"
        )

    month_word = plural_uk(months, "місяць", "місяці", "місяців")
    return (
        f"З нашим 20-м числом, кошеня 🤍\n\n"
        f"Сьогодні вже {months} {month_word} разом ({total_days} {day_word} від 20.06.2026).\n"
        f"Люблю тебе ще сильніше ✨"
    )


def load_state() -> Dict[str, object]:
    if not STATE_FILE.exists():
        return {"subscribers": [], "last_sent_month": ""}
    try:
        data = json.loads(STATE_FILE.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            return {"subscribers": [], "last_sent_month": ""}
        data.setdefault("subscribers", [])
        data.setdefault("last_sent_month", "")
        return data
    except Exception as exc:
        LOGGER.warning("Не вдалося прочитати %s: %s", STATE_FILE, exc)
        return {"subscribers": [], "last_sent_month": ""}


def save_state(state: Dict[str, object]) -> None:
    try:
        STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
        STATE_FILE.write_text(
            json.dumps(state, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
    except Exception as exc:
        LOGGER.warning("Не вдалося зберегти %s: %s", STATE_FILE, exc)


def remember_subscriber(chat_id: int) -> None:
    state = load_state()
    subs = set(int(x) for x in state.get("subscribers", []) if isinstance(x, int))
    if chat_id not in subs:
        subs.add(chat_id)
        state["subscribers"] = sorted(subs)
        save_state(state)


def pick_compliment(chat_id: int) -> str:
    prev = last_compliment_by_chat.get(chat_id)
    pool = [c for c in COMPLIMENTS if c != prev] or COMPLIMENTS
    chosen = random.choice(pool)
    last_compliment_by_chat[chat_id] = chosen
    return chosen


def build_main_menu_keyboard(web_app_url: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=f"{BUTTON_TEXT} 🤍",
                    web_app=WebAppInfo(url=web_app_url),
                )
            ],
            [
                InlineKeyboardButton(text="скільки ми разом", callback_data="menu:together"),
                InlineKeyboardButton(text="комплімент ✨", callback_data="menu:compliment"),
            ],
            [
                InlineKeyboardButton(text="відкрий, коли...", callback_data="menu:openwhen"),
                InlineKeyboardButton(text="мій настрій 🐾", callback_data="menu:mood"),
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


def build_openwhen_detail_keyboard(web_app_url: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="відкрити серце 🤍",
                    web_app=WebAppInfo(url=web_app_url),
                )
            ],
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
    rows.append([InlineKeyboardButton(text="назад у меню", callback_data="menu:home")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def build_back_keyboard(web_app_url: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=f"{BUTTON_TEXT} 🤍",
                    web_app=WebAppInfo(url=web_app_url),
                )
            ],
            [InlineKeyboardButton(text="назад у меню", callback_data="menu:home")],
        ]
    )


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
async def handle_start(message: Message) -> None:
    remember_subscriber(message.chat.id)
    web_app_url = get_required_env("WEB_APP_URL")
    await message.answer(
        MESSAGE_TEXT,
        reply_markup=build_main_menu_keyboard(web_app_url),
    )


@router.message(Command("compliment"))
async def handle_compliment_cmd(message: Message) -> None:
    remember_subscriber(message.chat.id)
    await message.answer(
        pick_compliment(message.chat.id),
        reply_markup=build_compliment_keyboard(),
    )


@router.message(Command("together"))
async def handle_together_cmd(message: Message) -> None:
    remember_subscriber(message.chat.id)
    web_app_url = get_required_env("WEB_APP_URL")
    await message.answer(
        format_together_text(),
        reply_markup=build_back_keyboard(web_app_url),
    )


@router.message(Command("openwhen"))
async def handle_openwhen_cmd(message: Message) -> None:
    remember_subscriber(message.chat.id)
    await message.answer(
        "Обери конверт, який зараз хочеться відкрити 💌",
        reply_markup=build_openwhen_keyboard(),
    )


@router.message(Command("mood"))
async def handle_mood_cmd(message: Message) -> None:
    remember_subscriber(message.chat.id)
    await message.answer(
        "Як ти зараз почуваєшся, кошеня? Натисни - і я одразу передам йому сигнал 🐾",
        reply_markup=build_mood_keyboard(),
    )


@router.message(Command("myid"))
async def handle_myid_cmd(message: Message) -> None:
    await message.answer(f"Твій chat_id: {message.chat.id}")


@router.callback_query(F.data == "menu:home")
async def cb_menu_home(callback: CallbackQuery) -> None:
    web_app_url = get_required_env("WEB_APP_URL")
    await safe_edit_or_send(
        callback,
        MESSAGE_TEXT,
        build_main_menu_keyboard(web_app_url),
    )
    await callback.answer()


@router.callback_query(F.data == "menu:together")
async def cb_menu_together(callback: CallbackQuery) -> None:
    web_app_url = get_required_env("WEB_APP_URL")
    await safe_edit_or_send(
        callback,
        format_together_text(),
        build_back_keyboard(web_app_url),
    )
    await callback.answer()


@router.callback_query(F.data == "menu:compliment")
async def cb_menu_compliment(callback: CallbackQuery) -> None:
    chat_id = callback.message.chat.id if callback.message else callback.from_user.id
    await safe_edit_or_send(
        callback,
        pick_compliment(chat_id),
        build_compliment_keyboard(),
    )
    await callback.answer()


@router.callback_query(F.data == "menu:openwhen")
async def cb_menu_openwhen(callback: CallbackQuery) -> None:
    await safe_edit_or_send(
        callback,
        "Обери конверт, який зараз хочеться відкрити 💌",
        build_openwhen_keyboard(),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("openwhen:"))
async def cb_openwhen_item(callback: CallbackQuery) -> None:
    key = (callback.data or "").split(":", 1)[1]
    item = OPEN_WHEN_ITEMS.get(key)
    if not item:
        await callback.answer("Конверт не знайдено", show_alert=False)
        return
    title, body = item
    web_app_url = get_required_env("WEB_APP_URL")
    await safe_edit_or_send(
        callback,
        f"💌 Відкрий, {title}\n\n{body}",
        build_openwhen_detail_keyboard(web_app_url),
    )
    await callback.answer()


@router.callback_query(F.data == "menu:mood")
async def cb_menu_mood(callback: CallbackQuery) -> None:
    await safe_edit_or_send(
        callback,
        "Як ти зараз почуваєшся, кошеня? Натисни - і я одразу передам йому сигнал 🐾",
        build_mood_keyboard(),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("mood:"))
async def cb_mood_item(callback: CallbackQuery, bot: Bot) -> None:
    key = (callback.data or "").split(":", 1)[1]
    item = MOOD_ITEMS.get(key)
    if not item:
        await callback.answer("Настрій не знайдено", show_alert=False)
        return

    _, reply_for_her, owner_note = item
    web_app_url = get_required_env("WEB_APP_URL")
    await safe_edit_or_send(
        callback,
        reply_for_her,
        build_back_keyboard(web_app_url),
    )
    await callback.answer("Сигнал відправлено 🤍")

    owner_chat_id = get_optional_int_env("OWNER_CHAT_ID")
    if owner_chat_id is not None and owner_chat_id != callback.from_user.id:
        sender = callback.from_user.first_name or "Полічка"
        if callback.from_user.username:
            sender = f"{sender} (@{callback.from_user.username})"
        try:
            await bot.send_message(
                owner_chat_id,
                f"🐾 Сигнал від {sender}:\n{owner_note}",
            )
        except Exception as exc:
            LOGGER.warning("Не вдалося надіслати сповіщення OWNER_CHAT_ID: %s", exc)


@router.inline_query()
async def handle_inline_query(inline_query: InlineQuery) -> None:
    mini_app_link = get_required_env("MINI_APP_LINK")
    # Inline-режим не підтримує web_app (Telegram повертає BUTTON_TYPE_INVALID),
    # тому використовуємо url із Direct Link Mini App.
    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=BUTTON_TEXT,
                    url=mini_app_link,
                )
            ]
        ]
    )

    query_text = (inline_query.query or "").strip().lower()
    results: List[InlineQueryResultArticle] = []
    for card_id, title, description, message_text in INLINE_CARDS:
        if query_text and query_text not in title.lower() and query_text not in message_text.lower():
            continue
        results.append(
            InlineQueryResultArticle(
                id=card_id,
                title=title,
                description=description,
                input_message_content=InputTextMessageContent(
                    message_text=message_text,
                ),
                reply_markup=keyboard,
            )
        )

    if not results:
        for card_id, title, description, message_text in INLINE_CARDS:
            results.append(
                InlineQueryResultArticle(
                    id=card_id,
                    title=title,
                    description=description,
                    input_message_content=InputTextMessageContent(
                        message_text=message_text,
                    ),
                    reply_markup=keyboard,
                )
            )

    await inline_query.answer(results, cache_time=5, is_personal=True)


async def monthly_anniversary_loop(bot: Bot) -> None:
    """Надсилає тепле привітання лише 20-го числа кожного місяця о 10:00 за Києвом."""
    while True:
        try:
            now = get_kyiv_now()
            month_key = f"{now.year:04d}-{now.month:02d}"
            if now.day == 20 and now.hour >= 10:
                state = load_state()
                if state.get("last_sent_month") != month_key:
                    celebration = build_monthly_celebration_text(now.date())
                    if celebration:
                        recipients: Set[int] = set(
                            int(x)
                            for x in state.get("subscribers", [])
                            if isinstance(x, int)
                        )
                        target_id = get_optional_int_env("TARGET_CHAT_ID")
                        if target_id is not None:
                            recipients.add(target_id)

                        if recipients:
                            web_app_url = get_required_env("WEB_APP_URL")
                            kb = InlineKeyboardMarkup(
                                inline_keyboard=[
                                    [
                                        InlineKeyboardButton(
                                            text=f"{BUTTON_TEXT} 🤍",
                                            web_app=WebAppInfo(url=web_app_url),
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
                                state["last_sent_month"] = month_key
                                save_state(state)
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            LOGGER.exception("Помилка у monthly_anniversary_loop: %s", exc)

        await asyncio.sleep(900)  # перевірка раз на 15 хвилин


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

    bot = Bot(token=bot_token)
    dp = Dispatcher()
    dp.include_router(router)

    await bot.set_my_commands(
        [
            BotCommand(command="start", description="Головне меню"),
            BotCommand(command="compliment", description="Теплий комплімент"),
            BotCommand(command="together", description="Скільки ми разом"),
            BotCommand(command="openwhen", description="Відкрий, коли..."),
            BotCommand(command="mood", description="Поділитись настроєм"),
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
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
