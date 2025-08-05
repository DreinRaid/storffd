from aiogram.types import BotCommand, BotCommandScopeDefault

async def set_bot_commands(bot):
    commands = [
        BotCommand(command="start", description="🚀 Запустить/Перезапустить бота"),
        BotCommand(command="broadcast", description="📢 Начать рассылку историй"),
    ]
    await bot.set_my_commands(commands, BotCommandScopeDefault())