import os
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

class Config:
    SECRET_KEY = os.getenv('SECRET_KEY', 'my-secret-key')
    SQLALCHEMY_DATABASE_URI = os.getenv('DATABASE_URL', 'sqlite:///content_rewards.db')
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    UPLOAD_FOLDER = 'static/uploads/avatars'

    # YouTube API
    YOUTUBE_API_KEY = os.getenv('YOUTUBE_API_KEY', 'your-youtube-api-key-here')

    # Google OAuth
    GOOGLE_CLIENT_CONFIG = {
        "web": {
            "client_id": os.getenv('GOOGLE_CLIENT_ID', 'your-google-client-id-here'),
            "client_secret": os.getenv('GOOGLE_CLIENT_SECRET', 'your-google-client-secret-here'),
            "redirect_uris": ["http://localhost:5000/auth/youtube/callback"],
            "auth_uri": "https://accounts.google.com/o/oauth2/auth",
            "token_uri": "https://oauth2.googleapis.com/token"
        }
    } 