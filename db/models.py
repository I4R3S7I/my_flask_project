from flask_login import UserMixin

from sqlalchemy import Column, Integer, String, Float, Text
from sqlalchemy.ext.declarative import declarative_base

Base = declarative_base()

class User(Base, UserMixin):

    __tablename__ = 'users'

    id = Column(Integer, primary_key=True)
    name = Column(String(80))
    last_name = Column(String(80))
    email = Column(String(120), unique=True)
    phone_number = Column(String(36))
    password_hash = Column(String(256))

class Book(Base):

    __tablename__ = 'books'

    id = Column(Integer, primary_key=True)
    title = Column(String(250), nullable=False)
    author = Column(String(150), nullable=False)
    price = Column(Float, nullable=False)
    genre = Column(String(100), nullable=False)
    cover = Column(String(500))
    description = Column(Text)
    rating = Column(Float, nullable=False)
    year = Column(Integer)


class Cartitem(Base):

    __tablename__ = 'Cartitem'

    id = Column(Integer, primary_key=True)
    user = Column(Integer, nullable=False)
    book = Column(Integer, nullable=False)
    amount = Column(Integer, nullable=False)