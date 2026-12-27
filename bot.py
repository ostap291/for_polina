import asyncio
import logging
import os

from aiogram import Bot, Dispatcher, Router
from aiogram.filters import CommandStart
from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    InlineQuery,
    InlineQueryResultArticle,
    InputTextMessageContent,
    Message,
    WebAppInfo,
)
from dotenv import load_dotenv

MESSAGE_TEXT = "щось важливе 🤍"
BUTTON_TEXT = "відкрити"

router = Router()


def get_required_env(name: str) -> str:
    value = os.getenv(name, "").strip()
    if not value:
        raise RuntimeError(
            f"Не задано обов'язкову змінну оточення {name}. Перевір файл .env."
        )
    return value


@router.message(CommandStart())
async def handle_start(message: Message) -> None:
    web_app_url = get_required_env("WEB_APP_URL")
    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=BUTTON_TEXT,
                    web_app=WebAppInfo(url=web_app_url),
                )
            ]
        ]
    )
    await message.answer(MESSAGE_TEXT, reply_markup=keyboard)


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

    result = InlineQueryResultArticle(
        id="polichka_secret_message",
        title=MESSAGE_TEXT,
        description="Надіслати інтерактивну сторінку у чат",
        input_message_content=InputTextMessageContent(
            message_text=MESSAGE_TEXT,
        ),
        reply_markup=keyboard,
    )

    await inline_query.answer([result], cache_time=5, is_personal=True)


async def main() -> None:
    load_dotenv()
    logging.basicConfig(level=logging.INFO)

    bot_token = get_required_env("BOT_TOKEN")
    get_required_env("MINI_APP_LINK")
    get_required_env("WEB_APP_URL")

    bot = Bot(token=bot_token)
    dp = Dispatcher()
    dp.include_router(router)

    try:
        await dp.start_polling(bot)
    finally:
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
