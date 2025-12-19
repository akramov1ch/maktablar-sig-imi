from aiogram import Router, F, Bot
from aiogram.types import Message, CallbackQuery, ReplyKeyboardRemove
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from sqlalchemy import select, func

from bot.database.core import async_session
from bot.database.models import Branch, SchoolClass, SuperAdmin
from bot.states import NewBranchState, AddSuperAdminState, ChangeBranchAdminState
from bot.config import config
from bot.keyboards.builders import build_main_menu, build_branch_list_kb, build_cancel_kb, build_admin_list_kb
from bot.filters import IsSuperAdmin

router = Router()

# XAVFSIZLIK: Bu routerga faqat Super Adminlar kira oladi
router.message.filter(IsSuperAdmin())
router.callback_query.filter(IsSuperAdmin())

# =========================================================
# 0. BEKOR QILISH (CANCEL)
# =========================================================
@router.message(F.text.contains("Bekor qilish"))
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
    buttons = [
        "🏢 Filial qo'shish",
        "📊 Statistika",
        "👤 Super Admin qo'shish",
        "♻️ Filial Adminini o'zgartirish",
        "🗑 Filialni o'chirish",
        "🗑 Super Adminni o'chirish"
    ]
    kb = build_main_menu(buttons, adjust=2)
    
    text = (
        "👨‍💼 <b>Super Admin Boshqaruv Paneli</b>\n\n"
        "Quyidagi bo'limlardan birini tanlang:"
    )
    await message.answer(text, reply_markup=kb, parse_mode="HTML")


# =========================================================
# 2. YANGI FILIAL QO'SHISH
# =========================================================
@router.message(F.text.endswith("Filial qo'shish"))
async def start_add_branch(message: Message, state: FSMContext):
    await message.answer(
        "✍️ <b>Yangi filial nomini kiriting:</b>\n(Masalan: Chilonzor filiali)",
        reply_markup=build_cancel_kb(),
        parse_mode="HTML"
    )
    await state.set_state(NewBranchState.name)

@router.message(NewBranchState.name)
async def set_branch_name(message: Message, state: FSMContext):
    await state.update_data(name=message.text)
    await message.answer(
        "👥 <b>Filial binosining umumiy sig'imini kiriting:</b>\n(Faqat raqam, masalan: 500)", 
        reply_markup=build_cancel_kb(),
        parse_mode="HTML"
    )
    await state.set_state(NewBranchState.capacity)

@router.message(NewBranchState.capacity)
async def set_branch_capacity(message: Message, state: FSMContext):
    if not message.text.isdigit():
        await message.answer("❌ Iltimos, faqat raqam kiriting!", reply_markup=build_cancel_kb())
        return
    
    await state.update_data(capacity=int(message.text))
    await message.answer(
        "👤 <b>Filialga mas'ul xodimning Telegram ID raqamini yuboring:</b>\n"
        "Xodim @userinfobot orqali o'z ID sini bilib olishi mumkin.",
        reply_markup=build_cancel_kb(),
        parse_mode="HTML"
    )
    await state.set_state(NewBranchState.admin_id)

@router.message(NewBranchState.admin_id)
async def set_branch_admin(message: Message, state: FSMContext):
    if not message.text.isdigit():
        await message.answer("❌ ID raqam faqat sonlardan iborat bo'lishi kerak.", reply_markup=build_cancel_kb())
        return

    admin_id = int(message.text)
    data = await state.get_data()

    async with async_session() as session:
        # Xodim band emasmi?
        existing = await session.execute(select(Branch).where(Branch.admin_id == admin_id))
        if existing.scalar():
            await message.answer("⚠️ Bu xodimga allaqachon boshqa filial biriktirilgan!", reply_markup=build_cancel_kb())
            return
        
        # Filial nomi band emasmi?
        existing_name = await session.execute(select(Branch).where(Branch.name == data['name']))
        if existing_name.scalar():
            await message.answer("⚠️ Bunday nomli filial allaqachon mavjud!", reply_markup=build_cancel_kb())
            return

        new_branch = Branch(
            name=data['name'],
            total_capacity=data['capacity'],
            admin_id=admin_id
        )
        session.add(new_branch)
        await session.commit()

    await message.answer(
        f"✅ <b>Muvaffaqiyatli qo'shildi!</b>\n\n"
        f"🏢 Filial: {data['name']}\n"
        f"👥 Sig'im: {data['capacity']}\n"
        f"👤 Admin ID: {admin_id}",
        parse_mode="HTML"
    )
    await state.clear()
    await admin_dashboard(message)


# =========================================================
# 3. STATISTIKA (MUKAMMAL FORMAT)
# =========================================================
@router.message(F.text.endswith("Statistika"))
async def select_branch_stats(message: Message):
    async with async_session() as session:
        result = await session.execute(select(Branch).order_by(Branch.id))
        branches = result.scalars().all()

    if not branches:
        await message.answer("📭 Hozircha filiallar yo'q.")
        return

    kb = build_branch_list_kb(branches, callback_prefix="stat_branch")
    await message.answer("📊 <b>Qaysi filial statistikasini ko'rmoqchisiz?</b>", reply_markup=kb, parse_mode="HTML")


@router.callback_query(F.data.startswith("stat_branch_"))
async def show_full_stats(callback: CallbackQuery):
    branch_id = int(callback.data.split("_")[2])
    
    async with async_session() as session:
        branch = await session.get(Branch, branch_id)
        result = await session.execute(
            select(SchoolClass)
            .where(SchoolClass.branch_id == branch_id)
            .order_by(SchoolClass.grade, SchoolClass.name)
        )
        classes = result.scalars().all()

    total_students = sum(c.current_students for c in classes)
    branch_free_slots = branch.total_capacity - total_students
    percent = (total_students / branch.total_capacity) * 100 if branch.total_capacity > 0 else 0

    report = (
        f"🏢 <b>{branch.name}</b> statistikasi\n\n"
        f"👥 <b>Umumiy sig'im:</b> {branch.total_capacity}\n"
        f"🎓 <b>Jami o'quvchilar:</b> {total_students}\n"
        f"✅ <b>Bo'sh joylar:</b> {branch_free_slots} ({100 - percent:.1f}%)\n"
        f"➖➖➖➖➖➖➖➖➖➖\n"
        f"📂 <b>SINFLAR KESIMIDA:</b>\n\n"
    )

    if not classes:
        report += "<i>Hozircha sinflar ochilmagan.</i>"
    else:
        for cls in classes:
            report += (
                f"🔹 <b>{cls.grade}-{cls.name} sinf:</b> {cls.current_students}/{cls.capacity}\n"
                f"   └ 👤 {cls.coordinator_name} | 📞 {cls.coordinator_phone}\n\n"
            )

    await callback.message.edit_text(report, parse_mode="HTML")


# =========================================================
# 4. SUPER ADMIN QO'SHISH
# =========================================================
@router.message(F.text.endswith("Super Admin qo'shish"))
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
@router.message(F.text.contains("Filial Adminini o'zgartirish"))
async def start_change_branch_admin(message: Message):
    async with async_session() as session:
        result = await session.execute(select(Branch).order_by(Branch.id))
        branches = result.scalars().all()
    
    if not branches:
        await message.answer("Filiallar yo'q.")
        return
    
    kb = build_branch_list_kb(branches, callback_prefix="change_admin")
    await message.answer("Qaysi filial adminini o'zgartirmoqchisiz?", reply_markup=kb)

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
        existing = await session.execute(select(Branch).where(Branch.admin_id == new_id))
        if existing.scalar():
            await message.answer("⚠️ Bu odam allaqachon boshqa filialga admin!", reply_markup=build_cancel_kb())
            return
            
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


# =========================================================
# 6. FILIALNI O'CHIRISH
# =========================================================
@router.message(F.text.endswith("Filialni o'chirish"))
async def start_delete_branch(message: Message):
    async with async_session() as session:
        result = await session.execute(select(Branch).order_by(Branch.id))
        branches = result.scalars().all()

    if not branches:
        await message.answer("📭 O'chirish uchun filiallar yo'q.")
        return

    kb = build_branch_list_kb(branches, callback_prefix="del_branch")
    await message.answer("🗑 <b>Qaysi filialni o'chirmoqchisiz?</b>\n(Diqqat: Filial ichidagi barcha sinflar va ma'lumotlar o'chib ketadi!)", reply_markup=kb, parse_mode="HTML")

@router.callback_query(F.data.startswith("del_branch_"))
async def delete_branch_confirm(callback: CallbackQuery):
    branch_id = int(callback.data.split("_")[2])
    
    async with async_session() as session:
        branch = await session.get(Branch, branch_id)
        if not branch:
            await callback.answer("Filial allaqachon o'chirilgan.", show_alert=True)
            await callback.message.delete()
            return
        
        branch_name = branch.name
        await session.delete(branch)
        await session.commit()
    
    await callback.answer(f"✅ {branch_name} o'chirildi!", show_alert=True)
    await callback.message.edit_text(f"🗑 <b>{branch_name}</b> va unga tegishli barcha ma'lumotlar bazadan o'chirildi.", parse_mode="HTML")


# =========================================================
# 7. SUPER ADMINNI O'CHIRISH
# =========================================================
@router.message(F.text.endswith("Super Adminni o'chirish"))
async def start_delete_super_admin(message: Message):
    async with async_session() as session:
        result = await session.execute(select(SuperAdmin))
        admins = result.scalars().all()

    if not admins:
        await message.answer("📭 O'chirish mumkin bo'lgan qo'shimcha Super Adminlar yo'q.")
        return

    kb = build_admin_list_kb(admins)
    await message.answer("🗑 <b>Qaysi Super Adminni o'chirmoqchisiz?</b>", reply_markup=kb, parse_mode="HTML")

@router.callback_query(F.data.startswith("del_admin_"))
async def delete_super_admin_confirm(callback: CallbackQuery):
    target_id = int(callback.data.split("_")[2])
    
    if target_id == callback.from_user.id:
        await callback.answer("⛔️ Siz o'zingizni o'chira olmaysiz!", show_alert=True)
        return

    async with async_session() as session:
        admin = await session.get(SuperAdmin, target_id)
        if not admin:
            await callback.answer("Bu admin allaqachon o'chirilgan.", show_alert=True)
            await callback.message.delete()
            return
        
        await session.delete(admin)
        await session.commit()
    
    await callback.answer(f"✅ Admin {target_id} o'chirildi!", show_alert=True)
    await callback.message.edit_text(f"🗑 Super Admin (ID: {target_id}) huquqlari olib tashlandi.")