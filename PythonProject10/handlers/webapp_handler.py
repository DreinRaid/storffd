from aiogram import Router, F, Bot
from aiogram.types import Message
import json
import os
import asyncio
import logging

from database import (
    get_all_accounts_by_user_id,
    get_all_proxies_by_user_id,
    add_proxy,
    delete_proxy
)

# Убираем все лишние импорты, которые нам тут больше не нужны

router = Router()


async def get_full_state_data(user_id):
    accounts = get_all_accounts_by_user_id(user_id)
    proxies = get_all_proxies_by_user_id(user_id)
    return {
        "type": "full_state",
        "accounts": accounts,
        "proxies": proxies
    }


@router.message(F.web_app_data)
async def handle_webapp_data(message: Message, bot: Bot):
    user_id = message.from_user.id
    try:
        data = json.loads(message.web_app_data.data)
        command = data.get("command")

        if command == "get_full_state":
            full_state = await get_full_state_data(user_id)
            # Отправляем JSON-код в чат для копирования
            await message.answer(
                "✅ Ваш код состояния готов. Скопируйте весь текст ниже и вставьте его в WebApp."
            )
            await message.answer(
                f"<pre>{json.dumps(full_state, indent=2)}</pre>"
            )

        elif command == "add_proxy":
            add_proxy(user_id, data.get("url"))
            await message.answer(
                f"✅ Прокси <code>{data.get('url')}</code> добавлен. Теперь запросите новый код состояния.")

        elif command == "delete_proxy":
            delete_proxy(data.get("proxy_id"))
            await message.answer(f"✅ Прокси #{data.get('proxy_id')} удален. Теперь запросите новый код состояния.")

        # Другие команды (проверка аккаунтов и т.д.) можно будет добавить сюда по аналогии
        # Например, команда 'check_all_accounts'

    except Exception as e:
        logging.error(f"Ошибка в webapp_handler: {e}")
        await message.answer(f"Произошла ошибка: {e}")