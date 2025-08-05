from aiogram import Router, F
from aiogram.types import CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from models import get_user_stats
from handlers.start_handler import show_main_menu

router = Router()

@router.callback_query(F.data == "profile")
async def show_profile(callback_query: CallbackQuery):
    user_id = callback_query.from_user.id
    stats = get_user_stats(user_id)

    text = (
        "<b>- Общая информация:</b>\n"
        f"👤 Идентификатор: <code>{user_id}</code>\n"
        "💳 Статус подписки: Отсутствует\n\n"
        "<b>- Статистика за всё время:</b>\n"
        f"👥 Загружено аккаунтов: {stats['uploaded_accounts']} шт.\n"
        f"👫 Заинвайчено: {stats['invited_users']} шт.\n"
        f"💬 Опубликовано историй: {stats['published_stories']} шт.\n"
        f"✉️ Отмечено юзеров: {stats['mentioned_users']} шт.\n"
        f"💭 Оставлено комментов: {stats['comments_left']} шт.\n"
        f"👀 Просмотрено историй: {stats['stories_viewed']} шт.\n"
        f"❤️ Поставлено реакций: {stats['reactions_put']} шт.\n"
        f"⚒️ Выполнено задач: {stats['tasks_completed']} шт.\n\n"
        "<b>- Статистика аккаунтов:</b>\n"
        f"✅ Валидные: {stats['valid_accounts']} шт.\n"
        f"⚙️ В работе: {stats['working_accounts']} шт.\n"
        f"💀 Нерабочие: {stats['invalid_accounts']} шт.\n"
        f"🚫 Спам-блок: {stats['spam_blocked_accounts']} шт.\n\n"
    )

    markup = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="🔙 Назад", callback_data="back_to_menu")]
        ]
    )

    await callback_query.message.edit_text(text, reply_markup=markup)
    await callback_query.answer()