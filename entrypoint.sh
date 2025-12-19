#!/bin/sh

# Migratsiyalarni tekshirish va qo'llash
echo "Applying database migrations..."
alembic upgrade head

# Botni ishga tushirish
echo "Starting bot..."
python -m bot.main