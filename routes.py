from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask import session as flask_session # Чтобы не путать с session БД
from flask_login import current_user, login_required, login_user, logout_user
from flask_wtf import FlaskForm
from wtforms import StringField, PasswordField, EmailField, RadioField, SubmitField
from wtforms.validators import InputRequired, Email, Length, EqualTo

from db.database import session_scope
from db.models import User, Book

from sqlalchemy import select, desc, or_

from werkzeug.security import generate_password_hash, check_password_hash

import random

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
    name = StringField('Имя', validators=[InputRequired(), Length(min=2, max=100)])
    last_name = StringField('Фамилия', validators=[InputRequired(), Length( min=2, max=100)])
    email = StringField('Email', validators=[InputRequired(), Email()])
    phone_number = StringField('Номер телефона', validators=[InputRequired(), Length(min=8, max=20)])
    password = PasswordField('Пароль', validators=[InputRequired(), Length(min=8, max=36)])
    confirm_password = PasswordField('Подтверждение пароля', validators=[InputRequired(), EqualTo('password')])

class SmsVerificationForm(FlaskForm):
    code = StringField('Введите код из СМС', validators=[InputRequired(), Length(min=4, max=6)])

class LoginForm(FlaskForm):
    email = StringField('Email', validators=[InputRequired(), Email()])
    password = PasswordField('Пароль', validators=[InputRequired(), Length(min=8, max=36)])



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
        
        # Генерируем случайный 4-значный код
        sms_code = str(random.randint(1000, 9999))

        # Имитация отправки: Выводим код в консоль терминала
        print("\n" + "="*40)
        print(f"СМС для {form.phone_number.data}: Ваш код подтверждения: {sms_code}")
        print("\n" + "="*40)
        
        # Сохраняем данные пользователя и код во временную сессию Flask
        flask_session['temp_user_data'] = {
            'name' : form.name.data,
            'last_name' : form.last_name.data,
            'email' : form.email.data,
            'phone_number' : form.phone_number.data,
            'password_hash' : generate_password_hash(form.password.data)
        }
        flask_session['sms_code'] = sms_code

        flash('Код подтверждения отправлен на ваш телефон!', category='info')
        return redirect(url_for('main.verify_sms'))
    
    elif form.errors:
        flash(str(form.errors), category='danger')

    return render_template('register.html', form=form)

@main_blueprint.route('/verify-sms', methods=['GET', 'POST'])
def verify_sms():
        # Проверяем, есть ли данные во временной сессии
        if 'temp_user_data' not in flask_session or 'sms_code' not in flask_session:
            flash('Сначала заполните форму регистрации.', category='warning')
            return redirect(url_for('main.register'))
        
        form = SmsVerificationForm()

        if form.validate_on_submit():
            # Проверяем введенный пользователем код
            if form.code.data == flask_session['sms_code']:
                user_data = flask_session['temp_user_data']

                # Код верный - создаем пользователя и сохраняем в БД
                user = User(name = user_data['name'],
                            last_name = user_data['last_name'],
                            email = user_data['email'],
                            phone_number = user_data['phone_number'],
                            password_hash = user_data['password_hash']
                            )
                with session_scope() as session:
                    session.add(user)

                # Очищаем временные данные из сессии Flask
                flask_session.pop('temp_user_data', None)
                flask_session.pop('sms_code', None)

                flash('Регистрация успешно завершена!', category='success')
                return redirect(url_for('main.login'))
            else:
                flash('Неверный код подтверждения!', category='danger')
        return render_template('verify_sms.html', form=form)

    
@main_blueprint.route('/login', methods=['GET', 'POST'])
def login():
    form = LoginForm()
    if form.validate_on_submit():
        with session_scope() as session:
            user = session.query(User).filter_by(email=form.email.data).first()

            # 1. Проверяем правильность пароля
            if user and check_password_hash(user.password_hash, form.password.data):
                # Генерируем случайный 4-значный код
                login_sms_code = str(random.randint(1000, 9999))

                # Имитация отправки: Выводим в консоль терминала
                print("\n" + "="*40)
                print(f"СМС для входа {user.phone_number}: Ваш код: {login_sms_code}")
                print("\n" + "="*40)

                # Сохраняем ID пользователя и код во временную сессию Flask
                flask_session['temp_login_user_id'] = user.id
                flask_session['login_sms_code'] = login_sms_code

                flash('Код подтверждения отправлен на ваш телефон!', category='info')
                return redirect(url_for('main.verify_login_sms'))
        flash('Login failed. Неправильный email или пароль.', category='danger')
    return render_template('login.html', form=form)

@main_blueprint.route('/verify-login-sms', methods=['GET', 'POST'])
def verify_login_sms():
    # Проверяем, есть ли данные о незавершенном входе в сессии
    if 'temp_login_user_id' not in flask_session or 'login_sms_code' not in flask_session:
        flash('Пожалуйста, сначала введите Email и пароль.', category='warning')
        return redirect(url_for('main.login'))
    
    form = SmsVerificationForm()

    if form.validate_on_submit():
        # 2. Проверяем введенный пользователем код
        if form.code.data == flask_session['login_sms_code']:
            user_id = flask_session['temp_login_user_id']

            # Загружаем пользователя из БД для авторизации в Flask-Login
            with session_scope() as session:
                user = session.query(User).get(user_id)
                if user:
                    session.expunge(user)
                    login_user(user)
            
            # Очищаем временные данные из сессии Flask
            flask_session.pop('temp_login_user_id', None)
            flask_session.pop('login_sms_code', None)
            
            flash('Вы успешно вошли в систему!', category='success')
            return redirect(url_for('main.home'))
        else:
            flash('Неверный код подтверждения!', category='danger')
            
    return render_template('verify_sms.html', form=form)

@main_blueprint.route('/logout', methods=['POST'])
@login_required
def logout():
    logout_user()
    flash('Вы успешно вышли из системы.', category='info')
    return redirect(url_for('main.home'))
