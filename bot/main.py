"""Telegram-бот AnonLex: /anonymize и /deanon (MVP-1 клиент, ADR-005).

Маппинги хранятся только в памяти процесса (zero-retention): после
перезапуска ключи исчезают. Секреты — только из окружения или .env
в корне репозитория (сам .env не коммитится, см. .gitignore).
"""

from __future__ import annotations

import asyncio
import logging
import os
import pathlib

from aiogram import Bot, Dispatcher, F, Router
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import BufferedInputFile, Message

from anonlex.deanon import restore_text
from anonlex.mapping import Mapping
from anonlex.pipeline import anonymize_docx

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)-8s | %(message)s")
logger = logging.getLogger(__name__)

router = Router()
MAPPINGS: dict[int, Mapping] = {}  # chat_id -> последний ключ (только в памяти)
MAX_SIZE = 20 * 1024 * 1024


class WaitDoc(StatesGroup):
    doc = State()


class WaitText(StatesGroup):
    text = State()


def _load_env_file() -> None:
    """Подхватывает секреты из .env в корне репозитория, если файл есть.

    Реальные переменные окружения имеют приоритет (setdefault): на VPS
    секреты задаёт деплой, а не файл.
    """
    env_path = pathlib.Path(__file__).resolve().parents[1] / ".env"
    if not env_path.exists():
        return
    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


@router.message(CommandStart())
async def cmd_start(message: Message) -> None:
    await message.answer(
        "AnonLex: команда /anonymize — пришли договор .docx, верну обезличенную копию и ключ.\n"
        "Команда /deanon — пришли ответ нейросети с плейсхолдерами, верну текст с реальными именами."
    )


@router.message(Command("anonymize"))
async def cmd_anonymize(message: Message, state: FSMContext) -> None:
    await state.set_state(WaitDoc.doc)
    await message.answer("Пришли файл .docx (до 20 МБ).")


@router.message(WaitDoc.doc, F.document)
async def handle_doc(message: Message, state: FSMContext) -> None:
    doc = message.document
    if not doc.file_name or not doc.file_name.lower().endswith(".docx"):
        await message.answer("Нужен файл .docx. Попробуй ещё раз или /start.")
        return
    if doc.file_size and doc.file_size > MAX_SIZE:
        await message.answer("Файл больше 20 МБ — не обрабатываю.")
        await state.clear()
        return
    await message.answer("Обрабатываю…")
    file = await message.bot.get_file(doc.file_id)
    content = await message.bot.download_file(file.file_path)
    try:
        result = await asyncio.to_thread(anonymize_docx, content.read())
    except Exception as exc:
        logger.error("Ошибка анонимизации в чате %s: %s", message.chat.id, exc)
        await message.answer("Не смог прочитать файл: битый .docx или не документ Word.")
        await state.clear()
        return

    MAPPINGS[message.chat.id] = result.mapping
    await message.answer_document(
        BufferedInputFile(result.docx, filename=f"anon_{doc.file_name}"),
        caption=f"Замен: {result.spans}. Ключ храню в памяти до перезапуска.",
    )
    payload = result.mapping.to_json()
    if len(payload) <= 4000:
        await message.answer(payload)
    else:
        await message.answer_document(
            BufferedInputFile(payload.encode("utf-8"), filename="mapping.json")
        )
    await state.clear()


@router.message(Command("deanon"))
async def cmd_deanon(message: Message, state: FSMContext) -> None:
    if message.chat.id not in MAPPINGS:
        await message.answer("Сначала выполни /anonymize — без ключа не расшифрую.")
        return
    await state.set_state(WaitText.text)
    await message.answer("Пришли текст ответа нейросети с плейсхолдерами.")


@router.message(WaitText.text, F.text)
async def handle_text(message: Message, state: FSMContext) -> None:
    await message.answer(restore_text(MAPPINGS[message.chat.id], message.text or ""))
    await state.clear()


async def main() -> None:
    _load_env_file()
    token = os.getenv("BOT_TOKEN")
    if not token:
        raise SystemExit("Нет BOT_TOKEN: впиши его в .env (см. .env.example)")
    proxy = os.getenv("BOT_PROXY")
    if proxy:
        from aiogram.client.session.aiohttp import AiohttpSession

        bot = Bot(token, session=AiohttpSession(proxy=proxy))
    else:
        bot = Bot(token)
    dp = Dispatcher()
    dp.include_router(router)
    logger.info("Бот AnonLex запущен (proxy: %s)", "да" if proxy else "нет")
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())