from aiogram import Router, F
from aiogram.types import Message, ReplyKeyboardMarkup, KeyboardButton, WebAppInfo, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext

# Импортируем нужные нам функции напрямую
from .story_sender_handler import logic_start_broadcast

router = Router()

# ----------------- ВАЖНО -----------------
# Убедись, что здесь твоя актуальная ссылка с GitHub Pages
WEB_APP_URL = "https://dreinraid.github.io/my-tg-webapp/"

def get_main_menu_keyboard():
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="📢 Рассылка")],
            [KeyboardButton(text="🗄 Аккаунты"), KeyboardButton(text="📱 Веб-интерфейс")]
        ],
        resize_keyboard=True,
        input_field_placeholder="Используй меню для навигации"
    )

@router.message(Command("start"))
async def cmd_start(message: Message, state: FSMContext):
    await state.clear()
    user_name = message.from_user.full_name
    text = f"👋 Привет, {user_name}!\n\nИспользуй кнопки ниже для навигации."
    await message.answer(text, reply_markup=get_main_menu_keyboard())

@router.message(F.text == "🗄 Аккаунты")
async def accounts_menu_message(message: Message, state: FSMContext):
    await state.clear()
    markup = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="🗄 Список аккаунтов", callback_data="show_accounts_list")],
            [InlineKeyboardButton(text="➕ Добавить аккаунт", callback_data="add_account")],
            [InlineKeyboardButton(text="🛠 Сбор аудитории", callback_data="parser_settings")],
            [InlineKeyboardButton(text="📱 Открыть WebApp", web_app=WebAppInfo(url=WEB_APP_URL))]
        ]
    )
    await message.answer("Меню управления аккаунтами. Расширенное управление доступно в WebApp.", reply_markup=markup)

@router.message(F.text == "📱 Веб-интерфейс")
async def show_webapp(message: Message):
    markup = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="🚀 Открыть панель управления", web_app=WebAppInfo(url=WEB_APP_URL))]
        ]
    )
    await message.answer(
        "Нажми кнопку ниже, чтобы открыть удобную веб-панель.",
        reply_markup=markup
    )

# Обработчик кнопки "Рассылка" из главного меню
@router.message(F.text == "📢 Рассылка")
async def broadcast_menu_message(message: Message, state: FSMContext):
    await logic_start_broadcast(message, state)


async def show_main_menu(message: Message, state: FSMContext):
    await cmd_start(message, state)