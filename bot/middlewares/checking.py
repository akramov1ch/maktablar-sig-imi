from typing import Callable, Dict, Any, Awaitable
from aiogram import BaseMiddleware
from aiogram.types import Message, CallbackQuery
from sqlalchemy import select

from bot.config import config
from bot.database.core import async_session
from bot.database.models import Branch, SuperAdmin

class CheckRoleMiddleware(BaseMiddleware):
    async def __call__(
        self,
        handler: Callable[[Message, Dict[str, Any]], Awaitable[Any]],
        event: Message | CallbackQuery,
        data: Dict[str, Any]
    ) -> Any:
        
        user_id = event.from_user.id

        # 1. .env dagi "Xo'jayin" adminlar (o'chirib bo'lmaydi)
        if user_id in config.ADMIN_IDS:
            return await handler(event, data)

        async with async_session() as session:
            # 2. Bazadagi qo'shilgan Super Adminlar
            is_super = await session.get(SuperAdmin, user_id)
            if is_super:
                return await handler(event, data)

            # 3. Filial Adminlari
            result = await session.execute(select(Branch).where(Branch.admin_id == user_id))
            branch = result.scalar()

        if branch:
            return await handler(event, data)

        # 4. Ruxsat yo'q
        if isinstance(event, Message):
            await event.answer("⛔️ <b>Sizga botdan foydalanishga ruxsat berilmagan.</b>", parse_mode="HTML")
        elif isinstance(event, CallbackQuery):
            await event.answer("⛔️ Ruxsat yo'q!", show_alert=True)
        return