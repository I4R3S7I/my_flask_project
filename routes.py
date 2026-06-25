from flask import Blueprint, flash, redirect, render_template, request, session, url_for
from flask import session as flask_session # Чтобы не путать с session БД
from flask_login import current_user, login_required, login_user, logout_user
from flask_wtf import FlaskForm
from wtforms import IntegerField, SelectField, StringField, PasswordField, EmailField, RadioField, SubmitField, ValidationError
from wtforms.validators import InputRequired, Email, Length, EqualTo, NumberRange, Optional

from db.database import session_scope
from db.models import User, Book, Order, Genre, CartItem, OrderItem, Review

from sqlalchemy import select, desc, or_
from sqlalchemy.orm import joinedload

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

# Вспомогательная функция для фильтрации книг
def filter_books_by_search(session, search_query):
    """
    Фильтрует книги по названию или автору, основываясь на поисковом запросе.
    """
    stmt = select(Book)
    if search_query:
        stmt = stmt.where(
            or_(
                Book.title.ilike(f"%{search_query}%"),
                Book.author.ilike(f"%{search_query}%")
            )
        )
    return session.execute(stmt).scalars().all()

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

class CartUpdateForm(FlaskForm):
    quantity = IntegerField(validators=[InputRequired(), NumberRange(min=1, max=99)])
    submit = SubmitField('Обновить')

class CheckoutForm(FlaskForm):
    shipping_method = SelectField(
        'Способ доставки', choices=[('самовывоз', 'Самовывоз'), ('до двери', 'Доставка до двери')],
        validators=[InputRequired()],
    )
    address = StringField('Адрес доставки', validators=[Optional(), Length(max=300)])
    submit = SubmitField('Подтвердить и оформить заказ')

    def validate_address(self, field):
        if self.shipping_method.data == 'до двери' and not field.data:
            raise ValidationError('Укажите адрес для доставки до двери')


@main_blueprint.route('/')
@main_blueprint.route('/home')
def home():
    # Открываем сессию БД
    with session_scope() as session:
        # Достаем все книги из БД
        all_books = session.execute(select(Book)).scalars().all()
        # Достаем все жанры из БД
        genres = get_all_genres(session)
        #Достаем топ-3 книги по рейтингу
        top_books = session.execute(
            select(Book).order_by(desc(Book.rating)).limit(3)
        ).scalars().all()
        
    return render_template('index.html', books=all_books, top_books=top_books, searched_books=None, search_query='', genres=genres, selected_genre=None)

@main_blueprint.route('/cart')
@login_required
def view_cart():
    with session_scope() as session:
        stmt = select(CartItem).where(CartItem.user_id == current_user.id)
        cart_items = session.execute(stmt).scalars().all()
        total_price = sum(item.book.price * item.quantity for item in cart_items)
    return render_template('view_cart.html', cart_items=cart_items, total_price=total_price)

@main_blueprint.route('/cart/add/<int:book_id>')
@login_required
def add_to_cart(book_id):
    with session_scope() as session:
        # 1. Проверяем существует ли книга в каталоге
        book_stmt = select(Book).where(Book.id == book_id)
        book = session.execute(book_stmt).scalar_one_or_none()
        if not book:
            flash('Книга не найдена.', category='danger')
            return redirect(url_for('main.home'))
        
        # 2. Ищем, есть ли эта книга в корзине у теущего пользователя
        cart_stmt = select(CartItem).where(
            CartItem.user_id == current_user.id,
            CartItem.book_id == book_id
        )
        cart_item = session.execute(cart_stmt).scalar_one_or_none()
        if cart_item:
            # Если книга уже в корзине, увеличиваем её количество
            cart_item.quantity += 1
        else:
            # Если книги нет, создаем новую запись в БД
            new_item = CartItem(user_id = current_user.id,
                                book_id = book_id,
                                quantity = 1)
            session.add(new_item)

        flash(f'Книга "{book.title}" успешно добавлена в корзину!', category='success')
        next_page = request.args.get('next') or request.referrer or url_for('main.home')
        return redirect(next_page)
    

@main_blueprint.route('/cart/increase/<int:item_id>')
@login_required
def increase_quantity(item_id):
    with session_scope() as session:
        stmt = select(CartItem).where(CartItem.id == item_id, CartItem.user_id == current_user.id)
        item = session.execute(stmt).scalar_one_or_none()
        if item:
            item.quantity += 1

        return redirect(url_for('main.view_cart'))

@main_blueprint.route('/cart/decrease/<int:item_id>')
@login_required
def decrease_quantity(item_id):
    with session_scope() as session:
        stmt = select(CartItem).where(CartItem.id == item_id, CartItem.user_id == current_user.id)
        item = session.execute(stmt).scalar_one_or_none()
        if item:
            if item.quantity > 1:
                item.quantity -= 1
            else:
                # Если книга осталась в количестве 1шт., при нажатии - удаляем её
                session.delete(item)
                flash('Книга удалена из корзины.', category='danger')

        return redirect(url_for('main.view_cart'))

@main_blueprint.route('/cart/decrease/<int:item_id>')
@login_required
def delete_item(item_id):
    with session_scope() as session:
        stmt = select(CartItem).where(CartItem.id == item_id, CartItem.user_id == current_user.id)
        item = session.execute(stmt).scalar_one_or_none()
        if item:
            session.delete(item)
            flash('Книга удалена из корзины.', category='danger')

        return redirect(url_for('main.view_cart'))

@main_blueprint.route('/orders')
@login_required
def view_orders():
    # Открываем сессию БД
    with session_scope() as session:
        # Получаем все заказы текущего пользователя, сортируя от новых к старым
        stmt = (
            select(Order)
            .where(Order.user_id == current_user.id)
            .options(joinedload(Order.items).joinedload(OrderItem.book))
            .order_by(Order.created_at.desc())
        )
        orders = session.execute(stmt).unique().scalars().all()
        return render_template('orders.html', orders=orders)

@main_blueprint.route('/checkout', methods=['GET', 'POST'])
@login_required
def checkout():
    with session_scope() as session:
        # 1.Проверяем, есть ли товары в корзине
        cart_stmt = select(CartItem).where(CartItem.user_id == current_user.id)
        cart_items = session.execute(cart_stmt).scalars().all()

        if not cart_items:
            flash('Невозможно офромить заказ. Ваша корзина пуста!', category='danger')
            return redirect(url_for('main.view_cart'))
        
        # Считаем итоговую сумму для отображения на странице оформления
        total_price = sum(item.book.price * item.quantity for item in cart_items)
        
        # 2.Обработка формы оформления (POST)
        if request.method == 'POST':
            delivery_method = request.form.get('delivery_method', 'courier')

            if delivery_method == 'pickup':
                pickup_point = request.form.get('pickup_point', '1')
                # Для самовывоза адрес не нужен, напишем заглушку
                city = 'Самовывоз'
                street = f'Пункт выдачи №{pickup_point}'
                house_number = '-'
                apartment = '-'
                zip_code = '-'
            else:
                # Для доставки до двери собираем данные для доставки
                city = request.form.get('city', '').strip()
                street = request.form.get('street', '').strip()
                house_number = request.form.get('house_number', '').strip()
                apartment = request.form.get('apartment', '').strip()
                zip_code = request.form.get('zip_code', '').strip()

                if not all([city, street, house_number, zip_code]):
                    flash('Пожалуйста, заполните все обязательные поля (город, улица, номер дома, почтовый индекс).', category='danger')
                    return redirect(url_for('main.checkout'), cart_items=cart_items, total_price=total_price)

            # 2.1 Создаем запись Заказа
            new_order = Order(
                user_id = current_user.id,
                status = 'pending',
                city = city,
                street = street,
                house_number = house_number,
                apartment = apartment,
                zip_code = zip_code
            )
            session.add(new_order)
            session.flush() # Получаем сгенерированный ID нового заказа

            # 2.2 Переносим товары из корзины в позиции заказа
            for item in cart_items:
                order_item = OrderItem(
                    order_id = new_order.id,
                    book_id = item.book_id,
                    quantity = item.quantity,
                    price = item.book.price
                )
                session.add(order_item)

                #2.2.1 Удаляем элемент из корзины
                session.delete(item)

            return redirect(url_for('main.order_success', order_id=new_order.id))
        
        # 3. Отображение страницы сбора данных (GET)
        return render_template('checkout.html', cart_items=cart_items, total_price=total_price)

@main_blueprint.route('/order-success/<int:order_id>')
@login_required
def order_success(order_id):
    #Страница успешного оформления
    return render_template('order_success.html', order_id=order_id)

@main_blueprint.route('/search')
def search():
    search_query = request.args.get('search', '').strip()
    if not search_query:
        # Если запроса нет, делаем редирект обратно к /home
        return redirect(url_for('main.home'))
    
    with session_scope() as session:
        searched_books = filter_books_by_search(session, search_query)
        genres=get_all_genres(session)
    return render_template('search.html', searched_books=searched_books, search_query=search_query, genres=genres)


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


@main_blueprint.route('/book/<int:book_id>')
def book_detail(book_id):
    with session_scope() as session:
        # Загружаем книгу, а также связные отзывы и авторов этих отзывов за один запрос
        stmt = (
            select(Book)
            .where(Book.id == book_id)
            .options(joinedload(Book.reviews).joinedload(Review.user))
        )
        book = session.execute(stmt).unique().scalar_one_or_none()
        
        # Если книга не найдена (например, ввели несуществующий ID вручную)
        if not book:
            flash('Книга не найдена.', category='danger')
            return redirect(url_for('main.home'))
            
        # Запрашиваем жанры, чтобы боковое меню каталога продолжало работать
        genres_stmt = select(Book.genre).where(Book.genre.is_not(None)).distinct()
        genres = session.execute(genres_stmt).scalars().all()
        
    return render_template("book_detail.html", book=book, genres=genres, selected_genre=None)

@main_blueprint.route('/book/<int:book_id>/review', methods=['GET', 'POST'])
@login_required
def leave_review(book_id):
    # 1.Открываем сессию БД и проверяем существует ли книги
    with session_scope() as session:
        book_stmt = select(Book).where(Book.id == book_id)
        book = session.execute(book_stmt).scalar_one_or_none()
        if not book:
            flash('Книга не найдена.', category='danger')
            return redirect(url_for('main.home'))
        
        # 2.Проверяем, не оставлял ли пользователь отзыв на эту книгу ранее
        existing_review_stmt = select(Review).where(
            Review.book_id == book_id,
            Review.user_id == current_user.id
        )
        existing_review = session.execute(existing_review_stmt).scalar_one_or_none()
        if existing_review:
            flash('Вы уже оставляли отзыв на эту книгу.', category='info')
            return redirect(url_for('main.book_detail', book_id=book_id))

        # 3.Обработка отправки формы (POST)
        if request.method == 'POST':
            score = request.form.get('score', type=int)
            text = request.form.get('text', '').strip()

            # Валидация оценки
            if not score or score < 1 or score > 5:
                flash('Пожалуйста, выберите оценку от 1 до 5.', category='info')
                return render_template('leave_review.html', book=book)
            
            # Создаем новый отзыв
            new_review = Review(
                user_id = current_user.id,
                book_id = book_id,
                score = score,
                text = text if text else None
            )

            session.add(new_review)

            flash('Спасибо! Ваш отзыв успешно добавлен.', category='success')
            return redirect(url_for('main.book_detail', book_id=book_id))
        
        # 4. Отображение страницы с формой (GET)
        return render_template('leave_review.html', book=book)

@main_blueprint.route('/register', methods=['GET', 'POST'])
def register():
    form = RegistrationForm()
    if form.validate_on_submit():
        with session_scope() as session:
            user = session.query(User).filter_by(email=form.email.data).first()
        if user:
            flash('Пользователь с таким Email уже зарегистрирован!', category='danger')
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
        flash('Сбой регистрации. Неправильный email или пароль.', category='danger')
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
