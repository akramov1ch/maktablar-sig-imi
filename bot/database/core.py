from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from sqlalchemy.orm import DeclarativeBase
from bot.config import config

# Bazaga ulanish dvigateli
engine = create_async_engine(config.DB_URL, echo=False)

# Sessiya yaratuvchi
async_session = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)

# Asosiy Model klassi
class Base(DeclarativeBase):
    pass

# Dependency Injection uchun (agar kerak bo'lsa)
async def get_db():
    async with async_session() as session:
        yield session