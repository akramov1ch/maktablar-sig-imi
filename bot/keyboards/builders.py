from aiogram.utils.keyboard import InlineKeyboardBuilder, ReplyKeyboardBuilder
from aiogram.types import InlineKeyboardMarkup, ReplyKeyboardMarkup

# =========================================================
# INLINE KEYBOARDS (Xabar tagida chiqadigan)
# =========================================================

def build_class_list_kb(classes: list, callback_prefix: str, back_callback: str = None) -> InlineKeyboardMarkup:
    """
    Branch Admin uchun sinflar ro'yxati.
    Format: "5-A (25/30)"
    """
    builder = InlineKeyboardBuilder()
    for cls in classes:
        text = f"{cls.grade}-{cls.name} ({cls.current_students}/{cls.capacity})"
        builder.button(text=text, callback_data=f"{callback_prefix}_{cls.id}")
    builder.adjust(2)
    
    if back_callback:
        builder.row()
        builder.button(text="🔙 Orqaga", callback_data=back_callback)
    return builder.as_markup()


def build_branch_list_kb(branches: list) -> InlineKeyboardMarkup:
    """
    Super Admin statistikasi uchun filiallar ro'yxati.
    Format: "Chilonzor filiali"
    """
    builder = InlineKeyboardBuilder()
    for branch in branches:
        builder.button(text=branch.name, callback_data=f"stat_branch_{branch.id}")
    builder.adjust(2)
    return builder.as_markup()


# =========================================================
# REPLY KEYBOARDS (Pastda chiqadigan)
# =========================================================

def build_main_menu(buttons: list, adjust: int = 2) -> ReplyKeyboardMarkup:
    """
    Asosiy menyu tugmalari.
    """
    builder = ReplyKeyboardBuilder()
    for text in buttons:
        builder.button(text=text)
    builder.adjust(adjust)
    return builder.as_markup(resize_keyboard=True, one_time_keyboard=False)


def build_cancel_kb() -> ReplyKeyboardMarkup:
    """
    Faqat 'Bekor qilish' tugmasi.
    """
    builder = ReplyKeyboardBuilder()
    builder.button(text="🚫 Bekor qilish")
    return builder.as_markup(resize_keyboard=True)