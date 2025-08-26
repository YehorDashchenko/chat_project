from sqlalchemy import Column, Integer, String, ForeignKey, create_engine, UniqueConstraint
from sqlalchemy.orm import relationship, declarative_base

Base = declarative_base()

class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True)
    username = Column(String, unique=True, index=True, nullable=False)
    password_hash = Column(String, nullable=False)

    rooms = relationship("UserRoom", back_populates="user", cascade="all, delete-orphan")

class ChatRoom(Base):
    __tablename__ = "chat_rooms"
    id = Column(Integer, primary_key=True)
    name = Column(String, unique=True, index=True, nullable=False)

    users = relationship("UserRoom", back_populates="room", cascade="all, delete-orphan")

class UserRoom(Base):
    __tablename__ = "user_rooms"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    room_id = Column(Integer, ForeignKey("chat_rooms.id"), nullable=False)
    __table_args__ = (UniqueConstraint("user_id", "room_id", name="uix_user_room"),)

    user = relationship("User", back_populates="rooms")
    room = relationship("ChatRoom", back_populates="users")

engine = create_engine("sqlite:///chat.db", echo=False, future=True)
