import os
from flask import Flask
from extensions import db, login_manager, migrate, init_app

app = Flask(__name__)
app.config['SECRET_KEY'] = 'your-secret-key'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///content_rewards.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['UPLOAD_FOLDER'] = 'static/uploads/avatars'  # Исправляем путь

# Инициализация расширений
init_app(app)

# Добавляем тестовые данные
with app.app_context():
    from models import User, Category
    # Добавляем тестового пользователя
    if not User.query.filter_by(username='testuser').first():
        test_user = User(
            username='testuser',
            password='testpassword',
            role='creator',
            balance=0.0
        )
        db.session.add(test_user)
    # Добавляем тестового спонсора
    if not User.query.filter_by(username='testsponsor').first():
        test_sponsor = User(
            username='testsponsor',
            password='testpassword',
            role='sponsor',
            balance=1000.0
        )
        db.session.add(test_sponsor)
    # Добавляем категории
    categories = ['music', 'edits', 'memes', 'ugc', 'with_face', 'without_face', 'reviews', 'tutorials']
    for cat in categories:
        if not Category.query.filter_by(name=cat).first():
            category = Category(name=cat)
            db.session.add(category)
    db.session.commit()

@login_manager.user_loader
def load_user(user_id):
    from models import User
    return User.query.get(int(user_id))

# Импорт и регистрация маршрутов
from routes import routes_bp
from auth import auth_bp
app.register_blueprint(routes_bp)
app.register_blueprint(auth_bp, url_prefix='/auth')

if __name__ == '__main__':
    os.environ['OAUTHLIB_INSECURE_TRANSPORT'] = '1'  # Добавляем для OAuth
    app.run(debug=True)