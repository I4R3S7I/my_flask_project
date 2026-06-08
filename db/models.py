from flask_login import UserMixin

from sqlalchemy import Column, Integer, String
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