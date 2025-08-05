from aiogram import Router, F
from aiogram.types import Message, CallbackQuery
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup

from telethon.sync import TelegramClient
from telethon.sessions import StringSession
from telethon.tl.functions.stories import SendStoryRequest
from telethon.tl.types import InputMediaUploadedPhoto, InputPeerSelf, InputPrivacyRuleAllowAll
from telethon.tl.functions.contacts import AddContactRequest
from telethon.tl.types import InputUser
from telethon.errors.rpcerrorlist import FloodWaitError, PeerFloodError, UserPrivacyRestrictedError

from config import API_ID, API_HASH
# --- ИЗМЕНЕНИЕ: Импортируем правильную функцию ---
from database import get_all_accounts_by_user_id
from proxy_manager import get_proxy_for_account
import os
import asyncio
import random
import logging

router = Router()
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

USER_DATA_DIR = "user_data"
if not os.path.exists(USER_DATA_DIR):
    os.makedirs(USER_DATA_DIR)


class StorySender(StatesGroup):
    waiting_for_photo = State()
    waiting_for_caption = State()


def get_audience_filepath(user_id):
    return os.path.join(USER_DATA_DIR, f"{user_id}_audience.txt")


# --- Новая функция с логикой ---
async def logic_start_broadcast(message: Message, state: FSMContext):
    user_id = message.from_user.id
    # --- ИЗМЕНЕНИЕ: Используем правильную функцию ---
    accounts = get_all_accounts_by_user_id(user_id)
    if not accounts:
        await message.answer("❌ У вас нет добавленных аккаунтов для рассылки.")
        return

    await message.answer("Отправь мне фото для будущей истории.")
    if state:
        await state.set_state(StorySender.waiting_for_photo)


# --- Обработчики ---
@router.callback_query(F.data == "start_broadcast")
@router.message(F.text == "📢 Рассылка")
async def start_broadcast_handler(event: Message | CallbackQuery, state: FSMContext):
    message = event if isinstance(event, Message) else event.message
    await logic_start_broadcast(message, state)
    if isinstance(event, CallbackQuery):
        await event.answer()


@router.callback_query(F.data == "add_to_contacts")
async def add_to_contacts_start(callback_query: CallbackQuery):
    user_id = callback_query.from_user.id
    filepath = get_audience_filepath(user_id)
    if not os.path.exists(filepath) or os.path.getsize(filepath) == 0:
        await callback_query.answer("❌ Файл с аудиторией пуст. Сначала соберите аудиторию.", show_alert=True)
        return
    await callback_query.message.edit_text(
        "⏳ Начинаю добавление пользователей в контакты... Это может занять много времени.")
    await callback_query.answer()
    asyncio.create_task(run_add_contacts(user_id, callback_query.bot))


async def run_add_contacts(user_id, bot):
    accounts = get_all_accounts_by_user_id(user_id)
    if not accounts:
        await bot.send_message(user_id, "⚠️ Не найдено ни одного аккаунта для работы.")
        return
    filepath = get_audience_filepath(user_id)
    with open(filepath, 'r') as f:
        audience_data = [line.strip().split(',') for line in f if ',' in line.strip()]
    if not audience_data:
        await bot.send_message(user_id, "⚠️ Файл с аудиторией пуст или имеет неверный формат (нужен id,access_hash).")
        return

    total_accounts = len(accounts)
    total_audience = len(audience_data)
    global_added_count = 0
    status_message = await bot.send_message(user_id, "Инициализация добавления контактов...")

    for i, (acc_id, session_str, status, proxy_id) in enumerate(accounts):
        client = None
        account_added_count = 0
        try:
            proxy = get_proxy_for_account(proxy_id)
            client = TelegramClient(StringSession(session_str), API_ID, API_HASH, proxy=proxy)
            await client.connect()
            if not await client.is_user_authorized():
                await bot.send_message(user_id, f"⚠️ Аккаунт #{acc_id} не авторизован. Пропускаю.")
                continue
            me = await client.get_me()
            for j, user_data_chunk in enumerate(audience_data):
                if len(user_data_chunk) < 2: continue
                user_id_to_add, access_hash_to_add = user_data_chunk
                await status_message.edit_text(
                    f"⚙️ Аккаунт: {me.first_name} ({i + 1}/{total_accounts})\n"
                    f"➕ Контакт: {j + 1}/{total_audience}\n"
                    f"✅ Добавлено этим аккаунтом: {account_added_count}"
                )
                try:
                    target_user = InputUser(user_id=int(user_id_to_add), access_hash=int(access_hash_to_add))
                    await client(
                        AddContactRequest(id=target_user, first_name=str(user_id_to_add), last_name='', phone=''))
                    account_added_count += 1
                    global_added_count += 1
                    await asyncio.sleep(random.randint(5, 10))
                except (PeerFloodError, FloodWaitError) as e:
                    wait_time = e.seconds if hasattr(e, 'seconds') else 60
                    await bot.send_message(user_id,
                                           f"⏳ Аккаунт {me.first_name} получил FloodWait на {wait_time} секунд. Отдыхаем...")
                    await asyncio.sleep(wait_time)
                except UserPrivacyRestrictedError:
                    logging.warning(
                        f"Не удалось добавить {user_id_to_add}: пользователь запретил добавлять себя в контакты.")
                    continue
                except Exception as e:
                    logging.error(f"Ошибка при добавлении контакта {user_id_to_add}: {e}")
                    await asyncio.sleep(5)
        except Exception as e:
            logging.error(f"Критическая ошибка на аккаунте #{acc_id}: {e}")
            await bot.send_message(user_id, f"⚠️ Критическая ошибка на аккаунте #{acc_id}: <code>{e}</code>")
        finally:
            if client and client.is_connected():
                await client.disconnect()
    await status_message.edit_text(
        f"🏁 Добавление контактов завершено!\n\n👥 Всего добавлено: {global_added_count} (с учетом дублей и ошибок).")


@router.message(StorySender.waiting_for_photo, F.photo)
async def photo_received(message: Message, state: FSMContext):
    photo_id = message.photo[-1].file_id
    await state.update_data(photo_id=photo_id)
    await message.answer("Отлично! Теперь введи текст для истории (подпись). Можно использовать разметку HTML.")
    await state.set_state(StorySender.waiting_for_caption)


@router.message(StorySender.waiting_for_caption, F.text)
async def caption_received(message: Message, state: FSMContext):
    caption = message.text
    data = await state.get_data()
    photo_id = data.get("photo_id")
    await state.clear()
    await message.answer("✅ Принято! Начинаю рассылку историй...")
    asyncio.create_task(run_story_broadcast(message.from_user.id, message.bot, photo_id, caption))


async def run_story_broadcast(user_id, bot, photo_id, caption):
    # --- ИЗМЕНЕНИЕ: Используем правильную функцию ---
    accounts = get_all_accounts_by_user_id(user_id)
    if not accounts:
        await bot.send_message(user_id, "⚠️ Не найдено ни одного аккаунта для рассылки.")
        return

    photo_file = await bot.get_file(photo_id)
    photo_path = os.path.join(USER_DATA_DIR, f"{photo_id}.jpg")
    await bot.download_file(photo_file.file_path, destination=photo_path)

    total_accounts, success_count, fail_count = len(accounts), 0, 0
    status_message = await bot.send_message(user_id, "Инициализация рассылки...")

    # --- ИЗМЕНЕНИЕ: Обновляем цикл для работы с новыми данными ---
    for i, (acc_id, session_str, status, proxy_id) in enumerate(accounts):
        try:
            await status_message.edit_text(
                f"⚙️ В работе: аккаунт #{acc_id} ({i + 1}/{total_accounts})\n"
                f"✅ Успешно: {success_count} | ❌ Ошибок: {fail_count}"
            )
        except Exception:
            pass

        client = None
        try:
            # Используем прокси, привязанный к аккаунту
            proxy = get_proxy_for_account(proxy_id)
            client = TelegramClient(StringSession(session_str), API_ID, API_HASH, proxy=proxy)
            await client.connect()

            if not await client.is_user_authorized():
                raise Exception("Сессия невалидна или отозвана.")

            await client.send_file('me', file=photo_path, caption=caption, is_story=True)

            success_count += 1
            await asyncio.sleep(random.randint(15, 45))

        except Exception as e:
            logging.error(f"Ошибка на аккаунте #{acc_id}: {e}")
            fail_count += 1
            await bot.send_message(user_id, f"⚠️ Ошибка на аккаунте #{acc_id}: <code>{e}</code>")
        finally:
            if client and client.is_connected():
                await client.disconnect()

    if os.path.exists(photo_path):
        os.remove(photo_path)

    final_text = (
        f"🏁 Рассылка завершена!\n\n"
        f"✅ Успешно отправлено: {success_count}\n"
        f"❌ Ошибок: {fail_count}"
    )
    await status_message.edit_text(final_text)