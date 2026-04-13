import os
from flask import Flask
from extensions import db, login_manager, migrate, init_app
from datetime import datetime, timedelta
from config import Config

app = Flask(__name__)
app.config.from_object(Config)

init_app(app)

@login_manager.user_loader
def load_user(user_id):
    from models import User
    return User.query.get(int(user_id))

from routes import routes_bp
from auth import auth_bp
app.register_blueprint(routes_bp)
app.register_blueprint(auth_bp, url_prefix='/auth')
def format_number(value):
    try:
        value = int(value) 
        if value >= 1000000:
            return f"{value // 1000000}M"
        elif value >= 1000:
            return f"{value // 1000}K"
        return str(value)
    except (ValueError, TypeError):
        return str(value)

app.jinja_env.filters['format_number'] = format_number

if __name__ == '__main__':
    os.environ['OAUTHLIB_INSECURE_TRANSPORT'] = '1'
    app.run(debug=True)