import asyncio
import logging
from aiogram import Bot, Dispatcher
from aiogram.fsm.storage.redis import RedisStorage

from bot.config import config
from bot.database.core import engine, Base
# Modellar yuklanishi shart, aks holda jadvallar yaratilmaydi
from bot.database.models import Branch, SchoolClass 
from bot.handlers import super_admin, branch_admin
from bot.middlewares.checking import CheckRoleMiddleware

async def main():
    logging.basicConfig(level=logging.INFO)
    
    # 1. BAZA JADVALLARINI YARATISH (Eng muhim qism)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    # 2. Redis va Botni sozlash
    storage = RedisStorage.from_url(config.REDIS_URL)
    bot = Bot(token=config.BOT_TOKEN)
    dp = Dispatcher(storage=storage)
    
    # Middleware
    dp.message.middleware(CheckRoleMiddleware())
    dp.callback_query.middleware(CheckRoleMiddleware())
    
    # Routerlar
    dp.include_router(super_admin.router)
    dp.include_router(branch_admin.router)
    
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())