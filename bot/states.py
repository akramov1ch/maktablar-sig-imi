from aiogram.fsm.state import State, StatesGroup

# 1. Super Admin: Yangi filial qo'shish uchun
class NewBranchState(StatesGroup):
    name = State()
    capacity = State()
    admin_id = State()

# 2. Branch Admin: Yangi sinf qo'shish uchun (BU YETISHMAYOTGAN EDI)
class NewClassState(StatesGroup):
    grade = State()
    name = State()
    capacity = State()
    current_students = State()
    coordinator_name = State()
    coordinator_phone = State()

# 3. Super Admin: Yangi Super Admin qo'shish uchun
class AddSuperAdminState(StatesGroup):
    user_id = State()

# 4. Super Admin: Filial adminini o'zgartirish uchun
class ChangeBranchAdminState(StatesGroup):
    new_admin_id = State()