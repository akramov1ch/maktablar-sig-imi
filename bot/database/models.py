from sqlalchemy import Column, Integer, String, BigInteger, ForeignKey
from sqlalchemy.orm import relationship
from bot.database.core import Base

class Branch(Base):
    __tablename__ = "branches"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, unique=True, nullable=False)
    total_capacity = Column(Integer, nullable=False)
    admin_id = Column(BigInteger, unique=True, nullable=False)
    classes = relationship("SchoolClass", back_populates="branch", cascade="all, delete-orphan")

class SchoolClass(Base):
    __tablename__ = "classes"
    id = Column(Integer, primary_key=True, index=True)
    branch_id = Column(Integer, ForeignKey("branches.id"), nullable=False)
    grade = Column(String, nullable=False)
    name = Column(String, nullable=False)
    capacity = Column(Integer, default=30)
    current_students = Column(Integer, default=0)
    coordinator_name = Column(String, nullable=False)
    coordinator_phone = Column(String, nullable=False)
    branch = relationship("Branch", back_populates="classes")

# --- YANGI JADVAL ---
class SuperAdmin(Base):
    __tablename__ = "super_admins"
    user_id = Column(BigInteger, primary_key=True, index=True)