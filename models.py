from extensions import db
from flask_login import UserMixin
from datetime import datetime

# Таблица связи между Campaign и Category
campaign_categories = db.Table('campaign_categories',
    db.Column('campaign_id', db.Integer, db.ForeignKey('campaign.id'), primary_key=True),
    db.Column('category_id', db.Integer, db.ForeignKey('category.id'), primary_key=True)
)

class User(db.Model, UserMixin):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password = db.Column(db.String(120), nullable=False)
    role = db.Column(db.String(20), nullable=False)
    balance = db.Column(db.Float, default=0.0)
    bio = db.Column(db.Text)
    avatar = db.Column(db.String(200))
    accepted_content_count = db.Column(db.Integer, default=0)
    youtube_channels = db.relationship('UserYouTubeChannel', backref='user', lazy=True)

    def __repr__(self):
        return f'<User {self.username}>'

class Category(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), unique=True, nullable=False)

    def __repr__(self):
        return f'<Category {self.name}>'

class Campaign(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(100), nullable=False)
    sponsor_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    budget = db.Column(db.Float, nullable=False)
    rate_per_1000_views = db.Column(db.Float, nullable=False)  # Стандартный CPM (вычисляется)
    custom_views = db.Column(db.Integer, nullable=True)  # Новое поле: кастомное количество просмотров
    custom_payout = db.Column(db.Float, nullable=True)  # Новое поле: кастомная выплата за custom_views
    available_until = db.Column(db.DateTime, nullable=True)
    requirements = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    categories = db.Column(db.String(200))
    avatar = db.Column(db.String(200))  # Avatar for campaign
    sponsor = db.relationship('User', backref='campaigns', lazy=True)
    contents = db.relationship('Content', backref='campaign', lazy=True)

    def __repr__(self):
        return f'<Campaign {self.title}>'

class Content(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    campaign_id = db.Column(db.Integer, db.ForeignKey('campaign.id'), nullable=False)
    title = db.Column(db.String(100), nullable=False)
    content_url = db.Column(db.String(200), nullable=False)
    views = db.Column(db.Integer, default=0)
    reward = db.Column(db.Float, default=0.0)
    brand_relevance = db.Column(db.Float, default=1.0)  # New field for BR
    status = db.Column(db.String(20), default='pending')  # 'pending', 'approved', 'rejected'
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    comment = db.Column(db.Text)  # New field for sponsor's comment

    user = db.relationship('User', backref='contents', lazy=True)

    def __repr__(self):
        return f'<Content {self.title}>'

class UserYouTubeChannel(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    channel_id = db.Column(db.String(100), nullable=False)
    channel_title = db.Column(db.String(100))

    def __repr__(self):
        return f'<UserYouTubeChannel {self.channel_id}>'