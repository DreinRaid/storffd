from aiogram import Router, F
from aiogram.types import CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton

router = Router()

@router.callback_query(F.data == "new_task")
async def new_task(callback_query: CallbackQuery):
    markup = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="🔙 Назад", callback_data="back_to_menu")]
        ]
    )
    await callback_query.message.edit_text("Этот раздел находится в разработке.", reply_markup=markup)
    await callback_query.answer()

@router.callback_query(F.data == "my_tasks")
async def my_tasks(callback_query: CallbackQuery):
    markup = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="🔙 Назад", callback_data="back_to_menu")]
        ]
    )
    await callback_query.message.edit_text("Этот раздел находится в разработке.", reply_markup=markup)
    await callback_query.answer()