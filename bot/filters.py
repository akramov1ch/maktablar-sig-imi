from aiogram.filters import BaseFilter
from aiogram.types import Message, CallbackQuery
from bot.config import config
from bot.database.core import async_session
from bot.database.models import SuperAdmin

class IsSuperAdmin(BaseFilter):
    async def __call__(self, event: Message | CallbackQuery) -> bool:
        user_id = event.from_user.id
        
        # 1. .env dagi adminlar
        if user_id in config.ADMIN_IDS:
            return True
            
        # 2. Bazadagi Super Adminlar
        async with async_session() as session:
            if await session.get(SuperAdmin, user_id):
                return True
                
        return False