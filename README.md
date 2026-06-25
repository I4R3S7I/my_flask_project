# Интернет-магазин книг

Веб-приложение на Flask для просмотра каталога книг, оформления заказов и оставления отзывов.

## Возможности

- Главная страница: ТОП-3 книги недели, жанры, поиск
- Каталог по жанрам и страница книги
- Регистрация с имитацией SMS-подтверждения (4-значный код в консоли)
- Вход / выход с подтверждением
- Корзина и оформление заказа (самовывоз / до двери)
- История заказов
- Отзывы с пересчётом средней оценки

## Структура проекта

```
project/
├── db/
│   ├── database.py          # Иницилизация БД, контекстный менеджер
│   ├── models.py            # SQLAlchemy-модели
├── static/                  # CSS, изображения, JS
├── templates/               # Jinja2-шаблоны (Bootstrap 5)
├── routes.py                # Blueprint-маршруты, Flask-WTF формы
├── config.py                # Конфигурация (SECRET_KEY, Database URI)
├── app.py                   # Запуск сервера
├── requirements.txt
└── README.md
```

## Модели данных

| Модель     | Описание |
|-----------|----------|
| User      | name, last_name, email, phone_number, password_hash|
| Book      | title, author, price, genre, cover, description, rating, year |
| Genre     | name (M2M с Book через book_genre) |
| CartItem  | user_id, book_id, quantity |
| Order     | user_id, created_at, status, city, street, house_number, apartment, zip_code, shipping_method |
| OrderItem | order_id, book_id, quantity, price |
| Review    | user_id, book_id, text, score, created_at |

### average_rating

Выбран **хранимый** подход: поле `Book.average_rating` пересчитывается методом `recalculate_average_rating()` при добавлении отзыва.

- Плюсы: быстрая сортировка и вывод в каталоге без JOIN
- Минусы: нужна синхронизация при изменении/удалении отзывов

### ТОП-3 книги недели

Определяется по количеству продаж (`OrderItem`) за последние 7 дней. Если продаж нет — fallback на `average_rating`.

## Установка и запуск

```bash
# 1. Клонировать репозиторий и перейти в папку
cd project

# 2. Создать виртуальное окружение
python -m venv venv

# Windows
venv\Scripts\activate

# Linux/macOS
# source venv/bin/activate

# 3. Установить зависимости
pip install -r requirements.txt

# 4. Запустить приложение
python run.py
```

Откройте в браузере: http://127.0.0.1:5000

### Пройдите регистрацию


## Безопасность

- Хэширование паролей: `werkzeug.security`
- CSRF-защита: Flask-WTF
- Валидация форм и уникальность email
- Корзина доступна только авторизованным пользователям

## Статусы заказов

`ожидает оплаты` → `оплачен` → `доставляется` → `доставлен` либо `отменен` 

После оформления заказ получает статус `ожидает оплаты`.
