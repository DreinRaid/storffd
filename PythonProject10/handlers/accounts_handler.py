from aiogram import Router, F
from aiogram.types import CallbackQuery, Message, InlineKeyboardMarkup, InlineKeyboardButton, FSInputFile
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup

from telethon.sync import TelegramClient
from telethon.sessions import StringSession
from telethon.errors.rpcerrorlist import SessionPasswordNeededError, PhoneCodeInvalidError, FloodWaitError, \
    UserNotParticipantError

from database import save_session, get_account_count, get_all_accounts_by_user_id, delete_account
from config import API_ID, API_HASH
from proxy_manager import get_proxy_for_account
import logging
import os
import asyncio

router = Router()
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

USER_DATA_DIR = "user_data"
if not os.path.exists(USER_DATA_DIR):
    os.makedirs(USER_DATA_DIR)


class AccountStates(StatesGroup):
    waiting_for_phone = State()
    waiting_for_code = State()
    waiting_for_password = State()
    waiting_for_channels = State()


running_tasks = {}


def get_audience_filepath(user_id):
    return os.path.join(USER_DATA_DIR, f"{user_id}_audience.txt")


# --- Новые функции с логикой ---
async def logic_download_audience(user_id, message: Message):
    filepath = get_audience_filepath(user_id)
    if os.path.exists(filepath) and os.path.getsize(filepath) > 0:
        document = FSInputFile(filepath, filename=f"audience_{user_id}.txt")
        await message.answer_document(document, caption="Ваш список собранной аудитории.")
        return True
    return False


async def logic_clear_audience(user_id):
    filepath = get_audience_filepath(user_id)
    if os.path.exists(filepath):
        os.remove(filepath)
        return True
    return False


def get_numeric_keyboard():
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="1", callback_data="code_1"),
             InlineKeyboardButton(text="2", callback_data="code_2"),
             InlineKeyboardButton(text="3", callback_data="code_3")],
            [InlineKeyboardButton(text="4", callback_data="code_4"),
             InlineKeyboardButton(text="5", callback_data="code_5"),
             InlineKeyboardButton(text="6", callback_data="code_6")],
            [InlineKeyboardButton(text="7", callback_data="code_7"),
             InlineKeyboardButton(text="8", callback_data="code_8"),
             InlineKeyboardButton(text="9", callback_data="code_9")],
            [InlineKeyboardButton(text="❌", callback_data="code_clear"),
             InlineKeyboardButton(text="0", callback_data="code_0"),
             InlineKeyboardButton(text="✅", callback_data="code_enter")]
        ]
    )


@router.callback_query(F.data == "add_account")
async def add_account_start(callback_query: CallbackQuery, state: FSMContext):
    await state.clear()
    msg = await callback_query.message.edit_text(
        "Отправь мне номер телефона для нового аккаунта (например, +79123456789).")
    await state.set_state(AccountStates.waiting_for_phone)
    await state.update_data(menu_message_id=msg.message_id)
    await callback_query.answer()


@router.message(AccountStates.waiting_for_phone)
async def process_phone_telethon(message: Message, state: FSMContext):
    phone_number = message.text
    data = await state.get_data()

    await message.delete()
    status_msg = await message.bot.edit_message_text("⏳ Подключаюсь к Telegram...", chat_id=message.chat.id,
                                                     message_id=data['menu_message_id'])

    try:
        # Прокси для добавления аккаунтов пока не используется, можно добавить при необходимости
        client = TelegramClient(StringSession(), API_ID, API_HASH)
        await client.connect()

        sent_code = await client.send_code_request(phone_number)
        await state.update_data(phone_number=phone_number, phone_code_hash=sent_code.phone_code_hash, client=client,
                                code="")

        await status_msg.edit_text("На номер отправлен код. Введи его с помощью клавиатуры.",
                                   reply_markup=get_numeric_keyboard())
        await state.set_state(AccountStates.waiting_for_code)

    except FloodWaitError as e:
        await status_msg.edit_text(f"⚠️ Слишком много попыток. Попробуй снова через {e.seconds} секунд.")
        await state.clear()
    except Exception as e:
        await status_msg.edit_text(f"⚠️ Произошла ошибка: <code>{e}</code>")
        logging.error(f"Ошибка при добавлении аккаунта (шаг 1): {e}")
        await state.clear()


@router.callback_query(AccountStates.waiting_for_code, F.data.startswith("code_"))
async def process_code_buttons(callback_query: CallbackQuery, state: FSMContext):
    action = callback_query.data.split('_')[1]
    data = await state.get_data()
    code = data.get("code", "")

    if action.isdigit():
        code += action
        await state.update_data(code=code)
        try:
            await callback_query.message.edit_text(f"Введи код: <code>{code}</code>",
                                                   reply_markup=get_numeric_keyboard())
        except Exception:
            pass
    elif action == "clear":
        code = ""
        await state.update_data(code=code)
        try:
            await callback_query.message.edit_text(f"Введи код: <code>{code}</code>",
                                                   reply_markup=get_numeric_keyboard())
        except Exception:
            pass
    elif action == "enter":
        if code:
            await process_code_final_telethon(callback_query, state, code)

    await callback_query.answer()


async def process_code_final_telethon(callback_query: CallbackQuery, state: FSMContext, code: str):
    data = await state.get_data()
    client: TelegramClient = data['client']
    phone_number = data['phone_number']
    phone_code_hash = data['phone_code_hash']
    status_msg = callback_query.message

    await status_msg.edit_text("⏳ Проверяю код...", reply_markup=None)

    try:
        await client.sign_in(phone=phone_number, code=code, phone_code_hash=phone_code_hash)

        session_string = client.session.save()
        save_session(callback_query.from_user.id, session_string)

        await status_msg.edit_text("✅ Аккаунт успешно добавлен!")
        await asyncio.sleep(2)
        await accounts_menu_callback(callback_query)

    except SessionPasswordNeededError:
        await status_msg.edit_text("🔐 У аккаунта включена двухфакторная аутентификация. Введи пароль.")
        await state.set_state(AccountStates.waiting_for_password)
    except PhoneCodeInvalidError:
        await status_msg.edit_text("❌ Неверный код. Попробуй добавить аккаунт заново.")
        await state.clear()
        if client.is_connected(): await client.disconnect()
        await asyncio.sleep(3)
        await accounts_menu_callback(callback_query)
    except Exception as e:
        await status_msg.edit_text(f"⚠️ Произошла ошибка: <code>{e}</code>")
        logging.error(f"Ошибка при добавлении аккаунта (шаг 2): {e}")
        await state.clear()
        if client.is_connected(): await client.disconnect()
    finally:
        if await state.get_state() not in [AccountStates.waiting_for_password] and client.is_connected():
            await client.disconnect()


@router.message(AccountStates.waiting_for_password)
async def process_password_telethon(message: Message, state: FSMContext):
    password = message.text
    data = await state.get_data()
    client: TelegramClient = data['client']

    await message.delete()
    status_msg = await message.bot.edit_message_text("⏳ Проверяю пароль...", chat_id=message.chat.id,
                                                     message_id=data['menu_message_id'])

    try:
        await client.sign_in(password=password)

        session_string = client.session.save()
        save_session(message.from_user.id, session_string)

        await status_msg.edit_text("✅ Аккаунт успешно добавлен!")
        await asyncio.sleep(2)
        callback_query_mock = CallbackQuery(id="mock", from_user=message.from_user, chat_instance="mock",
                                            message=status_msg, data="accounts_menu_main")
        await accounts_menu_callback(callback_query_mock)

    except Exception as e:
        await status_msg.edit_text(f"⚠️ Неверный пароль или ошибка: <code>{e}</code>. Попробуй снова.")
        logging.error(f"Ошибка при добавлении аккаунта (шаг 3): {e}")
        await state.set_state(AccountStates.waiting_for_password)
    finally:
        if await state.get_state() not in [AccountStates.waiting_for_password] and client.is_connected():
            await client.disconnect()


@router.callback_query(F.data == "show_accounts_list")
async def show_accounts_list(callback_query: CallbackQuery):
    user_id = callback_query.from_user.id
    loading_message = await callback_query.message.edit_text("⏳ Загружаю список аккаунтов...")

    accounts = get_all_accounts_by_user_id(user_id)
    text = "<b>Твои аккаунты:</b>\n\n"
    if accounts:
        for i, (acc_id, session_str, status, proxy_url) in enumerate(accounts):
            text += f"{i + 1}. Аккаунт #{acc_id} | Статус: {status}\n"
    else:
        text = "<i>У тебя еще нет добавленных аккаунтов.</i>"

    markup = InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text="🔙 Назад", callback_data="accounts_menu_main")]])
    await loading_message.edit_text(text, reply_markup=markup)
    await callback_query.answer()


@router.callback_query(F.data == "delete_account_menu")
async def delete_account_menu(callback_query: CallbackQuery):
    # Эта логика теперь лучше работает в WebApp
    await callback_query.answer("Пожалуйста, используйте WebApp для управления аккаунтами.", show_alert=True)


@router.callback_query(F.data.startswith("delete_"))
async def delete_account_confirm(callback_query: CallbackQuery):
    # Эта логика теперь лучше работает в WebApp
    await callback_query.answer("Пожалуйста, используйте WebApp для управления аккаунтами.", show_alert=True)


@router.callback_query(F.data == "accounts_menu_main")
async def accounts_menu_callback(callback_query: CallbackQuery):
    markup = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="🗄 Список аккаунтов", callback_data="show_accounts_list")],
            [InlineKeyboardButton(text="➕ Добавить аккаунт", callback_data="add_account")],
            [InlineKeyboardButton(text="🗑 Удалить аккаунт (в WebApp)", callback_data="delete_account_menu")],
            [InlineKeyboardButton(text="🛠 Сбор аудитории", callback_data="parser_settings")]
        ]
    )
    try:
        await callback_query.message.edit_text("Меню управления аккаунтами.", reply_markup=markup)
    except Exception:
        await callback_query.message.answer("Меню управления аккаунтами.", reply_markup=markup)
    await callback_query.answer()


async def parser_task_telethon(user_id, channels, bot, client: TelegramClient, status_message):
    logging.info(f"Начинаю парсинг для пользователя {user_id} с каналов: {channels}")
    parsed_users_data = set()
    try:
        await client.connect()
        for i, channel_raw in enumerate(channels):
            channel_clean = channel_raw.strip().split("/")[-1].replace('@', '')
            try:
                await status_message.edit_text(
                    f"⏳ Парсинг канала {i + 1}/{len(channels)}: <code>@{channel_clean}</code>\nСобрано: {len(parsed_users_data)} пользователей.")
            except Exception as e:
                logging.error(f"Не удалось обновить сообщение: {e}")

            try:
                async for user in client.iter_participants(channel_clean):
                    if not user.bot and user.username and hasattr(user, 'access_hash') and user.access_hash:
                        parsed_users_data.add(f"{user.id},{user.access_hash}")
            except UserNotParticipantError:
                await bot.send_message(user_id,
                                       f"⚠️ Аккаунт не является подписчиком канала <code>@{channel_clean}</code>. Пропускаю.")
                continue

        filepath = get_audience_filepath(user_id)
        with open(filepath, "w") as f:
            for user_data in parsed_users_data:
                f.write(f"{user_data}\n")

        markup = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="👥 Добавить в контакты", callback_data="add_to_contacts")],
            [InlineKeyboardButton(text="🚀 Начать рассылку", callback_data="start_broadcast")],
            [InlineKeyboardButton(text="📄 Скачать список (.txt)", callback_data="download_audience")],
            [InlineKeyboardButton(text="🗑 Очистить список", callback_data="clear_audience")],
            [InlineKeyboardButton(text="🔙 Назад", callback_data="parser_settings")]
        ])
        await status_message.edit_text(
            f"✅ <b>Парсинг завершен!</b>\nСобрано: {len(parsed_users_data)} пользователей.\n\nТеперь добавь их в контакты перед рассылкой.",
            reply_markup=markup)

    except Exception as e:
        logging.error(f"Ошибка при парсинге для пользователя {user_id}: {e}")
        await status_message.edit_text(f"⚠️ <b>Ошибка при парсинге:</b> <code>{e}</code>")
    finally:
        if client and client.is_connected(): await client.disconnect()
        if user_id in running_tasks: del running_tasks[user_id]


@router.message(AccountStates.waiting_for_channels)
async def process_channels_telethon(message: Message, state: FSMContext):
    data = await state.get_data()
    await message.delete()
    try:
        if 'menu_message_id' in data: await message.bot.delete_message(message.chat.id, data['menu_message_id'])
    except Exception:
        pass
    user_id = message.from_user.id
    channels = [c.strip() for c in message.text.split('\n') if c.strip()]
    accounts = get_all_accounts_by_user_id(user_id)
    if not accounts:
        await message.answer("⚠️ Не найдены аккаунты для парсинга.")
        await state.clear()
        return

    status_message = await message.answer("⏳ Подключаюсь к аккаунту для парсинга...")

    first_account = accounts[0]
    session_str = first_account[1]
    proxy_id = first_account[3]
    proxy = get_proxy_for_account(proxy_id)

    client = TelegramClient(StringSession(session_str), API_ID, API_HASH, proxy=proxy)

    task = asyncio.create_task(parser_task_telethon(user_id, channels, message.bot, client, status_message))
    running_tasks[user_id] = task
    await state.clear()


@router.callback_query(F.data == "parser_settings")
async def parser_settings_menu(callback_query: CallbackQuery):
    user_id = callback_query.from_user.id
    is_running = user_id in running_tasks
    filepath = get_audience_filepath(user_id)
    audience_count = 0
    if os.path.exists(filepath):
        with open(filepath, 'r') as f: audience_count = len(f.readlines())
    text = f"🛠 <b>Сбор аудитории</b>\n\nСтатус: {'🟢 Работает' if is_running else '🔴 Остановлен'}\nСобрано пользователей: {audience_count}"
    markup_buttons = []
    if is_running:
        markup_buttons.append([InlineKeyboardButton(text="⏹ Остановить сбор", callback_data="stop_parsing")])
    else:
        markup_buttons.append([InlineKeyboardButton(text="▶️ Начать новый сбор", callback_data="start_parsing")])
    if audience_count > 0:
        markup_buttons.append([InlineKeyboardButton(text="👥 Добавить в контакты", callback_data="add_to_contacts")])
        markup_buttons.append([InlineKeyboardButton(text="🚀 Начать рассылку", callback_data="start_broadcast")])
        markup_buttons.append([
            InlineKeyboardButton(text="📄 Скачать", callback_data="download_audience"),
            InlineKeyboardButton(text="🗑 Очистить", callback_data="clear_audience")
        ])
    markup_buttons.append([InlineKeyboardButton(text="🔙 Назад", callback_data="accounts_menu_main")])
    await callback_query.message.edit_text(text, reply_markup=InlineKeyboardMarkup(inline_keyboard=markup_buttons))
    await callback_query.answer()


@router.callback_query(F.data == "start_parsing")
async def request_channels(callback_query: CallbackQuery, state: FSMContext):
    if not get_all_accounts_by_user_id(callback_query.from_user.id):
        await callback_query.answer("⚠️ Нет аккаунтов для парсинга. Сначала добавь аккаунт.", show_alert=True)
        return
    msg = await callback_query.message.edit_text(
        "Отправь мне ссылки на каналы или их username, откуда парсить аудиторию. Каждый канал с новой строки.")
    await state.set_state(AccountStates.waiting_for_channels)
    await state.update_data(menu_message_id=msg.message_id)
    await callback_query.answer()


@router.callback_query(F.data == "stop_parsing")
async def stop_parsing(callback_query: CallbackQuery):
    user_id = callback_query.from_user.id
    if user_id in running_tasks:
        task = running_tasks[user_id]
        task.cancel()
        del running_tasks[user_id]
        await callback_query.answer("Парсинг остановлен.", show_alert=True)
    else:
        await callback_query.answer("Парсинг и не был запущен.", show_alert=True)
    await parser_settings_menu(callback_query)