import json

from flask import Flask
from flask_login import LoginManager

from config import settings
from db.database import init_db, session_scope

from db.models import User, Book
from routes import main_blueprint

app = Flask(__name__)
app.config['SECRET_KEY'] = settings.SECRET_KEY
app.register_blueprint(main_blueprint)

login_manager = LoginManager(app)
login_manager.login_view = 'login'


@login_manager.user_loader
def load_user(user_id):
    with session_scope() as session:
        user = session.query(User).get(user_id)
        if user:
            session.expunge(user)
        return user
    
@app.cli.command('import-books')
def import_books():
    with open('books_catalog.json', 'r', encoding='utf-8') as file:
        books_data = json.load(file)
        
    counter = 0
    for item in books_data:
        with session_scope() as session:
            existing_book = session.get(Book, item.get('id'))
            if not existing_book:
                new_book = Book(
                    id = item.get('id'),
                    title = item.get('title'),
                    author = item.get('author'),
                    price = item.get('price'),
                    genre = item.get('genre'),
                    cover = item.get('cover'),
                    description = item.get('description'),
                    rating = item.get('rating'),
                    year = item.get('year')
                )
                session.add(new_book)
                counter += 1
    print(f'Импорт завершен, добавлено новых книг: {counter}')

if __name__ == '__main__':
    init_db()
    app.run(debug=True)