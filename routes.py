from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_user, logout_user
from flask_wtf import FlaskForm
from wtforms import StringField, PasswordField, EmailField, RadioField, SubmitField
from wtforms.validators import InputRequired, Email, Length, EqualTo

from db.database import session_scope
from db.models import User, Book

from sqlalchemy import select, desc, or_

from werkzeug.security import generate_password_hash, check_password_hash

main_blueprint = Blueprint('main', '__name__')

GENRE_MAPPING = {
    'Фантастика, фэнтези' : ['Фантастика', 'Фэнтези'],
    'Научная и специальная литература' : ['Научная литература', 'Специальная литература'],
    'Домашний мир, кулинария' : ['Домашний мир', 'Кулинария'],
    'Путеводители, карты, ПДД' : ['Путеводители', 'Карты', 'ПДД'],
    'Творчество, саморазвитие' : ['Творчество', 'Саморазвитие'],
    'Красота, спорт, питание' : ['Красота', 'Спорт', 'Питание'],
    'Досуг, творчество' : ['Досуг', 'Творчество'],
    'Интерактивные, игровые книги' : ['Интерактивные книги', 'Игровые книги'],
    'Саморазвитие, карьера' : ['Саморазвитие', 'Карьера'],
    'Менеджмент, управление' : ['Менеджмент', 'Управление'],
    'Маркетинг, реклама' : ['Маркетинг', 'Реклама'],
    'Комиксы, манга, артбуки' : ['Комиксы', 'Манга', 'Артбуки']
}

# Вспомогательная функция, чтобы не дублировать запрос списка жанров
def get_all_genres(session):
    genres_stmt = select(Book.genre).where(Book.genre.is_not(None)).distinct()
    return session.execute(genres_stmt).scalars().all()



class RegistrationForm(FlaskForm):
    name = StringField('Name', validators=[InputRequired(), Length(min=2, max=100)])
    last_name = StringField('Last Name', validators=[InputRequired(), Length( min=2, max=100)])
    email = StringField('Email', validators=[InputRequired(), Email()])
    phone_number = StringField('Phone number', validators=[InputRequired(), Length(min=8, max=20)])
    password = PasswordField('Password', validators=[InputRequired(), Length(min=8, max=36)])
    confirm_password = PasswordField('Confirm Password', validators=[InputRequired(), EqualTo('password')])

class LoginForm(FlaskForm):
    email = StringField('Email', validators=[InputRequired(), Email()])
    password = PasswordField('Password', validators=[InputRequired(), Length(min=8, max=36)])



@main_blueprint.route('/home')
def home():
    # Получаем поисковый запрос из строки URL
    search_query = request.args.get('search', '').strip()

    # Открываем сессию БД
    with session_scope() as session:
        # Базовый запрос на выборку книг
        stmt = select(Book)
        # Достаем все книги из БД
        all_books = session.execute(stmt).scalars().all()
        # Достаем все жанры из БД
        genres = get_all_genres(session)
        # Делаем запрос на сортировку книг по рейтингу с ограничением в 3 книги
        stmt = (
            select(Book)
            .order_by(desc(Book.rating))
            .limit(3))
        #Достаем топ-3 книги по рейтингу
        top_books = session.execute(stmt).scalars().all()

        # Строка поиска на главной странице
        # Если поисковый запрос не пустой, фильтруем результаты
        if search_query:
            stmt = stmt.where(
                or_(
                    Book.title.ilike(f"%{search_query}%"),
                    Book.author.ilike(f"%{search_query}%")
                )
            )
        searched_books = session.execute(stmt).scalars().all()

    return render_template('home.html', books=all_books, top_books=top_books, searched_books=searched_books, search_query=search_query, genres=genres, selected_genre=None)


@main_blueprint.route('/genre/<string:genre_name>')
def by_genre(genre_name):
    with session_scope() as session:
        # 1. Проверяем, есть ли нажатый жанр в нашем словаре объединений
        if genre_name in GENRE_MAPPING:
            # Если есть, берем весь список: ["Комиксы", "Манга", "Артбуки"]
            target_genres = GENRE_MAPPING[genre_name]
            # Используем оператор .in_() для поиска любого совпадения
            stmt = select(Book).where(Book.genre.in_(target_genres))
        else:
            # Если это обычный одиночный жанр (например, "Детектив")
            stmt = select(Book).where(Book.genre == genre_name)
            
        books = session.execute(stmt).scalars().all()

    return render_template('genre.html', books=books, selected_genre=genre_name)


@main_blueprint.route("/book/<int:book_id>")
def book_detail(book_id):
    with session_scope() as session:
        # Ищем книгу в БД по ID
        book = session.get(Book, book_id)
        
        # Если книга не найдена (например, ввели несуществующий ID вручную)
        if not book:
            return "Книга не найдена", 404
            
        # Запрашиваем жанры, чтобы боковое меню каталога продолжало работать
        genres_stmt = select(Book.genre).where(Book.genre.is_not(None)).distinct()
        genres = session.execute(genres_stmt).scalars().all()
        
    return render_template("book_detail.html", book=book, genres=genres, selected_genre=None)

@main_blueprint.route('/register', methods=['GET', 'POST'])
def register():
    form = RegistrationForm()
    if form.validate_on_submit():
        with session_scope() as session:
            user = session.query(User).filter_by(email=form.email.data).first()
        if user:
            flash('User with this email already exists!', category='danger')
            return redirect(url_for('main.register', form=form))
        
        user = User(name = form.name.data,
                    last_name = form.last_name.data,
                    email = form.email.data,
                    phone_number = form.phone_number.data,
                    password_hash = generate_password_hash(form.password.data)
                    )
        with session_scope() as session:
            session.add(user)
        return redirect(url_for('main.login'))
    elif form.errors:
        flash(form.errors, category='danger')

    return render_template('register.html', form=form)
    
@main_blueprint.route('/login', methods=['GET', 'POST'])
def login():
    form = LoginForm()
    if form.validate_on_submit():
        with session_scope() as session:
            user = session.query(User).filter_by(email=form.email.data).first()
            if user and check_password_hash(user.password_hash, form.password.data):
                login_user(user)
                return redirect(url_for('main.home'))
        flash('Login failed', category='danger')
    return render_template('login.html', form=form)

@main_blueprint.route('/logout')
def logout():
    logout_user()
    return redirect(url_for('main.home'))
