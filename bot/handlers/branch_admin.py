from aiogram import Router, F, Bot
from aiogram.types import Message, CallbackQuery, ReplyKeyboardRemove
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from sqlalchemy import select, func

from bot.database.core import async_session
from bot.database.models import Branch, SchoolClass
from bot.states import NewClassState
from bot.config import config
from bot.keyboards.builders import build_class_list_kb, build_main_menu, build_cancel_kb

router = Router()

# Yordamchi funksiya: User ID orqali filialni topish
async def get_admin_branch(user_id: int):
    async with async_session() as session:
        result = await session.execute(select(Branch).where(Branch.admin_id == user_id))
        return result.scalar()

# =========================================================
# 0. BEKOR QILISH (CANCEL) - GLOBAL HANDLER
# =========================================================
@router.message(F.text.contains("Bekor qilish"))
async def cancel_branch_action(message: Message, state: FSMContext):
    current_state = await state.get_state()
    if current_state is None:
        await branch_start(message)
        return

    await state.clear()
    await message.answer("❌ Jarayon bekor qilindi.", reply_markup=ReplyKeyboardRemove())
    await branch_start(message)


# =========================================================
# 1. BOSHQARUV MENYUSI (PASTDA)
# =========================================================
@router.message(Command("start"))
async def branch_start(message: Message):
    branch = await get_admin_branch(message.from_user.id)
    
    # Agar xodim bo'lmasa va Super Admin ham bo'lmasa
    if not branch:
        if message.from_user.id not in config.ADMIN_IDS:
            await message.answer("⛔️ Kechirasiz, siz tizimda filial admini emassiz.")
        return

    # --- ASOSIY MENYU TUGMALARI ---
    buttons = [
        "➕ Sinf qo'shish", 
        "👤 O'quvchi qo'shish",
        "➖ O'quvchi chiqarish",
        "🗑 Sinfni o'chirish"
    ]
    
    # adjust=2: Birinchi qatorda 2 ta, keyingisida 2 ta tugma
    kb = build_main_menu(buttons, adjust=2)

    text = (
        f"👋 Assalomu alaykum, <b>{branch.name}</b> admini!\n\n"
        f"Pastdagi menyudan kerakli bo'limni tanlang:"
    )
    await message.answer(text, reply_markup=kb, parse_mode="HTML")


# =========================================================
# 2. SINF QO'SHISH (FSM)
# =========================================================
@router.message(F.text == "➕ Sinf qo'shish")
async def start_add_class(message: Message, state: FSMContext):
    await message.answer(
        "📚 <b>Sinf raqamini kiriting:</b>\n(Masalan: 1, 5, 11)", 
        reply_markup=build_cancel_kb(),
        parse_mode="HTML"
    )
    await state.set_state(NewClassState.grade)

@router.message(NewClassState.grade)
async def set_grade(message: Message, state: FSMContext):
    await state.update_data(grade=message.text)
    await message.answer(
        "🔤 <b>Sinf harfini (nomini) kiriting:</b>\n(Masalan: A, B, Green)", 
        reply_markup=build_cancel_kb(),
        parse_mode="HTML"
    )
    await state.set_state(NewClassState.name)

@router.message(NewClassState.name)
async def set_class_name(message: Message, state: FSMContext):
    await state.update_data(name=message.text)
    await message.answer(
        "👥 <b>Ushbu sinfning sig'imi nechta?</b>\n(Masalan: 30)", 
        reply_markup=build_cancel_kb(),
        parse_mode="HTML"
    )
    await state.set_state(NewClassState.capacity)

@router.message(NewClassState.capacity)
async def set_class_cap(message: Message, state: FSMContext):
    if not message.text.isdigit():
        await message.answer("❌ Iltimos, faqat raqam kiriting.", reply_markup=build_cancel_kb())
        return
    await state.update_data(capacity=int(message.text))
    await message.answer(
        "🎓 <b>Hozir sinfda nechta o'quvchi bor?</b>\n(Agar yangi sinf bo'lsa 0 yozing)", 
        reply_markup=build_cancel_kb(),
        parse_mode="HTML"
    )
    await state.set_state(NewClassState.current_students)

@router.message(NewClassState.current_students)
async def set_current_std(message: Message, state: FSMContext):
    if not message.text.isdigit():
        await message.answer("❌ Iltimos, faqat raqam kiriting.", reply_markup=build_cancel_kb())
        return

    current_val = int(message.text)
    data = await state.get_data()
    capacity_val = data.get('capacity', 0)

    # VALIDATSIYA: O'quvchi soni sig'imdan ko'p bo'lmasligi kerak
    if current_val > capacity_val:
        await message.answer(
            f"⛔️ <b>Mantiqiy xatolik!</b>\n\n"
            f"Siz kiritgan o'quvchilar soni (<b>{current_val}</b>) sinf sig'imidan (<b>{capacity_val}</b>) oshib ketdi.\n"
            f"Iltimos, {capacity_val} dan oshmaydigan to'g'ri sonni qayta kiriting:",
            reply_markup=build_cancel_kb(),
            parse_mode="HTML"
        )
        return

    await state.update_data(current_students=current_val)
    await message.answer(
        "👤 <b>Sinf rahbarining (koordinator) Ism Familiyasi:</b>", 
        reply_markup=build_cancel_kb(),
        parse_mode="HTML"
    )
    await state.set_state(NewClassState.coordinator_name)

@router.message(NewClassState.coordinator_name)
async def set_coord_name(message: Message, state: FSMContext):
    await state.update_data(coordinator_name=message.text)
    await message.answer(
        "📞 <b>Koordinator telefon raqami:</b>", 
        reply_markup=build_cancel_kb(),
        parse_mode="HTML"
    )
    await state.set_state(NewClassState.coordinator_phone)

@router.message(NewClassState.coordinator_phone)
async def finish_add_class(message: Message, state: FSMContext):
    data = await state.get_data()
    branch = await get_admin_branch(message.from_user.id)
    
    if not branch:
        await message.answer("Xatolik: Filial topilmadi.", reply_markup=ReplyKeyboardRemove())
        await state.clear()
        return

    async with async_session() as session:
        new_class = SchoolClass(
            branch_id=branch.id,
            grade=data['grade'],
            name=data['name'],
            capacity=data['capacity'],
            current_students=data['current_students'],
            coordinator_name=data['coordinator_name'],
            coordinator_phone=message.text
        )
        session.add(new_class)
        await session.commit()
    
    await state.clear()
    
    await message.answer(
        f"✅ <b>Sinf muvaffaqiyatli qo'shildi!</b>\n"
        f"🏫 {data['grade']}-{data['name']} sinfi.\n"
        f"Rahbar: {data['coordinator_name']}",
        parse_mode="HTML"
    )
    await branch_start(message)


# =========================================================
# 3. O'QUVCHI QO'SHISH
# =========================================================
@router.message(F.text == "👤 O'quvchi qo'shish")
async def show_add_student_menu(message: Message):
    branch = await get_admin_branch(message.from_user.id)
    
    async with async_session() as session:
        result = await session.execute(
            select(SchoolClass)
            .where(SchoolClass.branch_id == branch.id)
            .order_by(SchoolClass.grade, SchoolClass.name)
        )
        classes = result.scalars().all()

    if not classes:
        await message.answer("⚠️ Hozircha sinflar yo'q. Avval sinf qo'shing!")
        return

    kb = build_class_list_kb(classes, callback_prefix="add_std")
    await message.answer("🎓 <b>Qaysi sinfga o'quvchi qo'shmoqchisiz?</b>", reply_markup=kb, parse_mode="HTML")

@router.callback_query(F.data.startswith("add_std_"))
async def add_student_to_class(callback: CallbackQuery, bot: Bot):
    class_id = int(callback.data.split("_")[2])
    
    async with async_session() as session:
        school_class = await session.get(SchoolClass, class_id)
        branch = await session.get(Branch, school_class.branch_id)
        
        # 1. Sinf sig'imini tekshirish
        if school_class.current_students >= school_class.capacity:
            await callback.answer("⛔️ Sinf to'lgan! Joy yo'q.", show_alert=True)
            return
        
        # 2. Filial umumiy sig'imini tekshirish
        total_res = await session.execute(
            select(func.sum(SchoolClass.current_students)).where(SchoolClass.branch_id == branch.id)
        )
        current_total = total_res.scalar() or 0
        
        if current_total >= branch.total_capacity:
            await callback.answer("⛔️ Filial binosi to'liq to'lgan!", show_alert=True)
            return

        # 3. Qo'shish
        school_class.current_students += 1
        await session.commit()
        await session.refresh(school_class)
        
        # 4. Adminlarga xabar
        new_total = current_total + 1
        msg = (
            f"📢 <b>YANGI O'QUVCHI QO'SHILDI</b> ➕\n\n"
            f"📍 Filial: {branch.name}\n"
            f"🏫 Sinf: {school_class.grade}-{school_class.name}\n"
            f"📊 Sinfda: {school_class.current_students} (Bo'sh: {school_class.capacity - school_class.current_students})\n"
            f"🏢 Filialda: {new_total} (Bo'sh: {branch.total_capacity - new_total})"
        )
        for admin_id in config.ADMIN_IDS:
            try: await bot.send_message(admin_id, msg, parse_mode="HTML")
            except: pass

    await callback.answer("✅ O'quvchi qo'shildi!", show_alert=True)
    await show_add_student_menu(callback.message)


# =========================================================
# 4. O'QUVCHI CHIQARISH
# =========================================================
@router.message(F.text == "➖ O'quvchi chiqarish")
async def show_remove_student_menu(message: Message):
    branch = await get_admin_branch(message.from_user.id)
    
    async with async_session() as session:
        result = await session.execute(
            select(SchoolClass)
            .where(SchoolClass.branch_id == branch.id)
            .order_by(SchoolClass.grade, SchoolClass.name)
        )
        classes = result.scalars().all()

    if not classes:
        await message.answer("⚠️ Hozircha sinflar yo'q.")
        return

    kb = build_class_list_kb(classes, callback_prefix="del_std")
    await message.answer("📤 <b>Qaysi sinfdan o'quvchi ketdi?</b>", reply_markup=kb, parse_mode="HTML")

@router.callback_query(F.data.startswith("del_std_"))
async def remove_student_from_class(callback: CallbackQuery, bot: Bot):
    class_id = int(callback.data.split("_")[2])
    
    async with async_session() as session:
        school_class = await session.get(SchoolClass, class_id)
        branch = await session.get(Branch, school_class.branch_id)
        
        if school_class.current_students <= 0:
            await callback.answer("⚠️ Sinfda o'quvchi yo'q-ku!", show_alert=True)
            return

        school_class.current_students -= 1
        await session.commit()
        await session.refresh(school_class)
        
        total_res = await session.execute(
            select(func.sum(SchoolClass.current_students)).where(SchoolClass.branch_id == branch.id)
        )
        new_total = total_res.scalar() or 0
        
        msg = (
            f"📉 <b>O'QUVCHI KETDI</b> ➖\n\n"
            f"📍 Filial: {branch.name}\n"
            f"🏫 Sinf: {school_class.grade}-{school_class.name}\n"
            f"📊 Sinfda qoldi: {school_class.current_students}\n"
            f"🏢 Filialda qoldi: {new_total}"
        )
        for admin_id in config.ADMIN_IDS:
            try: await bot.send_message(admin_id, msg, parse_mode="HTML")
            except: pass

    await callback.answer("✅ O'quvchi o'chirildi!", show_alert=True)
    await show_remove_student_menu(callback.message)


# =========================================================
# 5. SINFNI O'CHIRISH
# =========================================================
@router.message(F.text == "🗑 Sinfni o'chirish")
async def show_delete_class_menu(message: Message):
    branch = await get_admin_branch(message.from_user.id)
    
    async with async_session() as session:
        result = await session.execute(
            select(SchoolClass)
            .where(SchoolClass.branch_id == branch.id)
            .order_by(SchoolClass.grade, SchoolClass.name)
        )
        classes = result.scalars().all()

    if not classes:
        await message.answer("⚠️ O'chirish uchun sinflar yo'q.")
        return

    kb = build_class_list_kb(classes, callback_prefix="delete_class")
    await message.answer("🗑 <b>Qaysi sinfni o'chirmoqchisiz?</b>\n(Diqqat: Sinf va undagi o'quvchilar soni o'chib ketadi!)", reply_markup=kb, parse_mode="HTML")

@router.callback_query(F.data.startswith("delete_class_"))
async def delete_class_confirm(callback: CallbackQuery):
    class_id = int(callback.data.split("_")[2])
    
    async with async_session() as session:
        school_class = await session.get(SchoolClass, class_id)
        if not school_class:
            await callback.answer("Sinf allaqachon o'chirilgan.", show_alert=True)
            await callback.message.delete()
            return
        
        class_name = f"{school_class.grade}-{school_class.name}"
        await session.delete(school_class)
        await session.commit()
    
    await callback.answer(f"✅ {class_name} sinfi o'chirildi!", show_alert=True)
    await show_delete_class_menu(callback.message)