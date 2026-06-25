from datetime import datetime

from flask_login import UserMixin

from sqlalchemy import create_engine, Column, Integer, String, Text, Numeric, Float, DateTime, ForeignKey, Table, UniqueConstraint, func, event
from sqlalchemy.orm import declarative_base, relationship, Session
from wtforms import DateTimeField

Base = declarative_base()

# Связующая таблица для Книг и Жанров
book_genres = Table('book_genres', Base.metadata,
    Column('book_id', Integer, ForeignKey('books.id', ondelete='CASCADE'), primary_key=True),
    Column('genre_id', Integer, ForeignKey('genres.id', ondelete='CASCADE'), primary_key=True)
)
class User(Base, UserMixin):

    __tablename__ = 'users'

    id = Column(Integer, primary_key=True)
    name = Column(String(80), nullable=False)
    last_name = Column(String(80), nullable=False)
    email = Column(String(120), unique=True, nullable=False, index=True)
    phone_number = Column(String(36), nullable=False)
    password_hash = Column(String(256), nullable=False)
    
    # Отношения
    cart_items = relationship('CartItem', back_populates='user', cascade='all, delete-orphan')
    orders = relationship('Order', back_populates='user')
    reviews = relationship('Review', back_populates='user')

class Genre(Base):

    __tablename__ = 'genres'

    id = Column(Integer, primary_key=True)
    name = Column(String(50), unique=True, nullable=False)

    # Обратная связь к книгам через промежуточную таблицу
    books = relationship('Book', secondary=book_genres, back_populates='genres')

class Book(Base):

    __tablename__ = 'books'

    id = Column(Integer, primary_key=True)
    title = Column(String(250), nullable=False, index=True)
    author = Column(String(150), nullable=False, index=True)
    price = Column(Float, nullable=False)
    genre = Column(String(100), nullable=False)
    cover = Column(String(500))
    description = Column(Text, nullable=False)
    rating = Column(Float, default=0.0, nullable=False, index=True)
    year = Column(Integer, nullable=False)

    # Связь многие-ко-многим с жанрами
    genres = relationship('Genre', secondary=book_genres, back_populates='books')
    reviews = relationship('Review', back_populates='book', lazy=True, cascade="all, delete-orphan")

class CartItem(Base):

    __tablename__ = 'cart_items'

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey('users.id', ondelete='CASCADE'), nullable=False, index=True)
    book_id = Column(Integer, ForeignKey('books.id', ondelete='CASCADE'), nullable=False, index=True)
    quantity = Column(Integer, default=1, nullable=False)

    user = relationship('User', back_populates='cart_items')
    book = relationship('Book')

class Order(Base):

    __tablename__ = 'orders'

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey('users.id', ondelete='SET NULL'), nullable=True, index=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    status = Column(String(50), default='pending', nullable=False) # pending, paid, shipped, delivered, cancelled
    # Поля адреса доставки
    city = Column(String(100), nullable=False)
    street = Column(String(150), nullable=False)
    house_number = Column(String(20), nullable=False)
    apartment = Column(String(20), nullable=True)
    zip_code = Column(String(20), nullable=False)
    
    # Связь со списком позиций в заказе
    user = relationship('User', back_populates='orders')
    items = relationship('OrderItem', back_populates='order', cascade="all, delete-orphan")

class OrderItem(Base):

    __tablename__ = 'order_items'

    id = Column(Integer, primary_key=True)
    order_id = Column(Integer, ForeignKey('orders.id', ondelete='CASCADE'), nullable=False, index=True)
    book_id = Column(Integer, ForeignKey('books.id', ondelete='RESTRICT'), nullable=False)
    quantity = Column(Integer, nullable=False)
    price = Column(Numeric(10, 2), nullable=False) 
    
    order = relationship('Order', back_populates='items')
    book = relationship('Book')


class Review(Base):
    __tablename__ = 'reviews'
    
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey('users.id', ondelete='CASCADE'), nullable=False)
    book_id = Column(Integer, ForeignKey('books.id', ondelete='CASCADE'), nullable=False, index=True)
    text = Column(Text, nullable=True)
    score = Column(Integer, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    user = relationship('User', back_populates='reviews')
    book = relationship('Book', back_populates='reviews')

    # Ограничение уникальности
    __table_args__ = (
        UniqueConstraint('user_id', 'book_id', name='_user_book_review_uc'),
    )


def update_book_rating(session: Session, book_id: int):
    
    """Вспомогательная функция для подсчета и сохранения среднего рейтинга книги"""
    if not book_id:
        return
    
    # 1.Запрашиваем из БД AVG всех оценок для данной книги
    result = session.query(func.avg(Review.score)).filter(Review.book_id == book_id).scalar()

    # 2.Округляем до 1 знака после запятой
    new_rating = round(result, 1) if result is not None else 0.0

    # 3. Обновляем денормализованное поле rating в таблице книг
    session.query(Book).filter(Book.id == book_id).update({'rating':new_rating})


#Слушатель событий сессии (AFTER_FLUSH)
@event.listens_for(Session, 'after_flush')
def receive_after_flush(session, flush_context):
    """
    Срабатывает автоматически перед коммитом, когда изменения уже подготовлены для отправки в БД.
    Определяет, какие книги затронуты изменениями в отзывах.
    """
    books_to_update = set() # Используем set(), чтобы избежать дубликатов id книг

    # 1. Ищем новые добавленные отзывы
    for obj in session.new:
        if isinstance(obj, Review):
            books_to_update.add(obj.book_id)
    
    # 2. Ищем измененные отзывы
    for obj in session.dirty:
        if isinstance(obj, Review):
            state = event.inspect(obj)
            # Проверяем историю изменений полей score и book_id
            history_score = state.attrs.score.history
            history_book = state.attrs.book_id.history

            if history_score.has_changes() or history_book.has_changes():
                books_to_update.add(obj.book_id)

    # 3. Ищем удаленные отзывы
    for obj in session.deleted:
        if isinstance(obj, Review):
            books_to_update.add(obj.book_id)
    
    # Запускаем функцию пересчета для каждой обновленной книги
    for book_id in books_to_update:
        update_book_rating(session, book_id)
