from aiogram import Router, F, Bot
from aiogram.types import Message, CallbackQuery, ReplyKeyboardRemove
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from sqlalchemy import select, func

from bot.database.core import async_session
from bot.database.models import Branch, SchoolClass, SuperAdmin
from bot.states import NewBranchState, AddSuperAdminState, ChangeBranchAdminState
from bot.config import config
from bot.keyboards.builders import build_main_menu, build_branch_list_kb, build_cancel_kb

router = Router()

# DIQQAT: Filterni olib tashlaymiz, chunki endi Middleware o'zi tekshiradi
# router.message.filter(...) <-- BU KERAK EMAS ENDI

# =========================================================
# 0. BEKOR QILISH
# =========================================================
@router.message(F.text == "🚫 Bekor qilish")
async def cancel_action(message: Message, state: FSMContext):
    await state.clear()
    await message.answer("❌ Jarayon bekor qilindi.", reply_markup=ReplyKeyboardRemove())
    await admin_dashboard(message)

# =========================================================
# 1. ASOSIY MENYU
# =========================================================
@router.message(Command("start"))
@router.message(Command("admin"))
async def admin_dashboard(message: Message):
    # Faqat Super Admin ekanligini qayta tekshirish (Middleware o'tkazgan bo'lsa ham)
    user_id = message.from_user.id
    is_super = False
    
    if user_id in config.ADMIN_IDS:
        is_super = True
    else:
        async with async_session() as session:
            if await session.get(SuperAdmin, user_id):
                is_super = True
    
    if not is_super:
        return # Branch adminlar bu menyuni ko'rmaydi

    buttons = [
        "🏢 Filial qo'shish",
        "📊 Statistika",
        "👤 Super Admin qo'shish",      # YANGI
        "♻️ Filial Adminini o'zgartirish" # YANGI
    ]
    kb = build_main_menu(buttons, adjust=2)
    
    text = (
        "👨‍💼 <b>Super Admin Boshqaruv Paneli</b>\n\n"
        "Quyidagi bo'limlardan birini tanlang:"
    )
    await message.answer(text, reply_markup=kb, parse_mode="HTML")

# ... (Filial qo'shish va Statistika kodlari o'zgarishsiz qoladi) ...
# ... (Eski kodlaringizni shu yerda qoldiring: start_add_branch, select_branch_stats va h.k) ...

# =========================================================
# 4. YANGI SUPER ADMIN QO'SHISH
# =========================================================
@router.message(F.text == "👤 Super Admin qo'shish")
async def start_add_super_admin(message: Message, state: FSMContext):
    await message.answer(
        "👤 <b>Yangi Super Adminning Telegram ID raqamini yuboring:</b>",
        reply_markup=build_cancel_kb(),
        parse_mode="HTML"
    )
    await state.set_state(AddSuperAdminState.user_id)

@router.message(AddSuperAdminState.user_id)
async def save_super_admin(message: Message, state: FSMContext):
    if not message.text.isdigit():
        await message.answer("❌ ID faqat raqam bo'lishi kerak!", reply_markup=build_cancel_kb())
        return
    
    new_admin_id = int(message.text)
    
    async with async_session() as session:
        # Oldin borligini tekshirish
        if await session.get(SuperAdmin, new_admin_id) or new_admin_id in config.ADMIN_IDS:
            await message.answer("⚠️ Bu foydalanuvchi allaqachon Super Admin!", reply_markup=build_cancel_kb())
            return
        
        new_sa = SuperAdmin(user_id=new_admin_id)
        session.add(new_sa)
        await session.commit()
    
    await message.answer(f"✅ <b>{new_admin_id}</b> muvaffaqiyatli Super Admin qilindi!", parse_mode="HTML")
    await state.clear()
    await admin_dashboard(message)

# =========================================================
# 5. FILIAL ADMININI O'ZGARTIRISH
# =========================================================
@router.message(F.text == "♻️ Filial Adminini o'zgartirish")
async def start_change_branch_admin(message: Message):
    async with async_session() as session:
        result = await session.execute(select(Branch).order_by(Branch.id))
        branches = result.scalars().all()
    
    if not branches:
        await message.answer("Filiallar yo'q.")
        return
    
    # Filial tanlash uchun o'sha eski builderni ishlatamiz, lekin callback prefix boshqacha
    # Buning uchun builders.py da prefixni o'zgartirish imkoni bo'lishi kerak yoki
    # oddiygina qo'lda yasaymiz:
    from aiogram.utils.keyboard import InlineKeyboardBuilder
    builder = InlineKeyboardBuilder()
    for branch in branches:
        builder.button(text=branch.name, callback_data=f"change_admin_{branch.id}")
    builder.adjust(2)
    
    await message.answer("Qaysi filial adminini o'zgartirmoqchisiz?", reply_markup=builder.as_markup())

@router.callback_query(F.data.startswith("change_admin_"))
async def ask_new_branch_admin(callback: CallbackQuery, state: FSMContext):
    branch_id = int(callback.data.split("_")[2])
    await state.update_data(branch_id=branch_id)
    
    await callback.message.answer(
        "👤 <b>Yangi filial adminining Telegram ID sini yuboring:</b>",
        reply_markup=build_cancel_kb(),
        parse_mode="HTML"
    )
    await state.set_state(ChangeBranchAdminState.new_admin_id)

@router.message(ChangeBranchAdminState.new_admin_id)
async def save_new_branch_admin(message: Message, state: FSMContext):
    if not message.text.isdigit():
        await message.answer("❌ ID raqam bo'lishi kerak.", reply_markup=build_cancel_kb())
        return
    
    new_id = int(message.text)
    data = await state.get_data()
    branch_id = data['branch_id']
    
    async with async_session() as session:
        # 1. Bu odam boshqa filialga admin emasmi?
        existing = await session.execute(select(Branch).where(Branch.admin_id == new_id))
        if existing.scalar():
            await message.answer("⚠️ Bu odam allaqachon boshqa filialga admin!", reply_markup=build_cancel_kb())
            return
            
        # 2. Yangilash
        branch = await session.get(Branch, branch_id)
        old_admin = branch.admin_id
        branch.admin_id = new_id
        await session.commit()
    
    await message.answer(
        f"✅ <b>Filial admini o'zgardi!</b>\n\n"
        f"🏢 Filial: {branch.name}\n"
        f"Eski Admin: {old_admin}\n"
        f"Yangi Admin: {new_id}",
        parse_mode="HTML"
    )
    await state.clear()
    await admin_dashboard(message)