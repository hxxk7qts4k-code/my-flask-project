from flask import Blueprint, render_template, request, redirect, session, url_for, flash, current_app
from flask_login import login_required, current_user
from extensions import db
from models import User, Campaign, Content, UserYouTubeChannel, Category, campaign_categories
from datetime import datetime
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from sqlalchemy.orm import joinedload
import re
import os
from werkzeug.utils import secure_filename
from config import Config

SCOPES = ['https://www.googleapis.com/auth/youtube.readonly']
GOOGLE_CLIENT_CONFIG = Config.GOOGLE_CLIENT_CONFIG

routes_bp = Blueprint('routes', __name__)

VALID_CATEGORIES = ['music', 'edits', 'memes', 'ugc', 'with_face', 'without_face', 'reviews', 'tutorials']

def validate_categories(categories_str):
    if not categories_str:
        return ''
    # Разбиваем строку на список категорий, убираем пробелы, приводим к нижнему регистру
    categories = [cat.strip().lower() for cat in categories_str.split(',')]
    # Оставляем только допустимые категории
    valid_cats = [cat for cat in categories if cat in VALID_CATEGORIES]
    # Объединяем обратно в строку
    return ','.join(valid_cats)

UPLOAD_FOLDER = 'static/uploads/avatars'
CAMPAIGN_UPLOAD_FOLDER = 'static/uploads/campaigns'
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif'}

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

@routes_bp.route('/')
def index():
    return redirect(url_for('auth.login'))

@routes_bp.route('/sponsor_dashboard', methods=['GET', 'POST'])
@login_required
def sponsor_dashboard():
    if current_user.role != 'sponsor':
        flash('Access denied', 'error')
        return redirect(url_for('auth.login'))
    
    form_data = {}
    if request.method == 'POST':
        form_data = {
            'title': request.form.get('title', ''),
            'budget': request.form.get('budget', ''),
            'custom_views': request.form.get('custom_views', ''),
            'custom_payout': request.form.get('custom_payout', ''),
            'available_until': request.form.get('available_until', ''),
            'requirements': request.form.get('requirements', ''),
            'categories': request.form.getlist('categories')
        }
        
        # Отладочный вывод
        print("request.form:", request.form)
        print("categories:", form_data['categories'])
        
        if not form_data['categories']:
            flash('Please select at least one category', 'error')
            content_filter = request.args.get('content_filter', 'all')
            campaigns = Campaign.query.options(
                joinedload(Campaign.contents).joinedload(Content.user)
            ).filter_by(sponsor_id=current_user.id).all()
            if content_filter != 'all':
                for campaign in campaigns:
                    campaign.contents = [content for content in campaign.contents if content.status == content_filter]
            return render_template('sponsor_dashboard.html', campaigns=campaigns, content_filter=content_filter, form_data=form_data)
        
        try:
            custom_views = int(form_data['custom_views'])
            custom_payout = float(form_data['custom_payout'])
            
            if custom_views <= 0:
                flash('Number of views must be greater than 0', 'error')
                content_filter = request.args.get('content_filter', 'all')
                campaigns = Campaign.query.options(
                    joinedload(Campaign.contents).joinedload(Content.user)
                ).filter_by(sponsor_id=current_user.id).all()
                if content_filter != 'all':
                    for campaign in campaigns:
                        campaign.contents = [content for content in campaign.contents if content.status == content_filter]
                return render_template('sponsor_dashboard.html', campaigns=campaigns, content_filter=content_filter, form_data=form_data)
            
            if custom_payout <= 0:
                flash('Payout must be greater than 0', 'error')
                content_filter = request.args.get('content_filter', 'all')
                campaigns = Campaign.query.options(
                    joinedload(Campaign.contents).joinedload(Content.user)
                ).filter_by(sponsor_id=current_user.id).all()
                if content_filter != 'all':
                    for campaign in campaigns:
                        campaign.contents = [content for content in campaign.contents if content.status == content_filter]
                return render_template('sponsor_dashboard.html', campaigns=campaigns, content_filter=content_filter, form_data=form_data)
            
            # Вычисляем стандартный CPM: (custom_payout / custom_views) * 1000
            rate_per_1000_views = (custom_payout / custom_views) * 1000
            
        except ValueError:
            flash('Custom views and payout must be valid numbers', 'error')
            content_filter = request.args.get('content_filter', 'all')
            campaigns = Campaign.query.options(
                joinedload(Campaign.contents).joinedload(Content.user)
            ).filter_by(sponsor_id=current_user.id).all()
            if content_filter != 'all':
                for campaign in campaigns:
                    campaign.contents = [content for content in campaign.contents if content.status == content_filter]
            return render_template('sponsor_dashboard.html', campaigns=campaigns, content_filter=content_filter, form_data=form_data)
        
        categories = validate_categories(','.join(form_data['categories']))
        
        if form_data['available_until']:
            available_until = datetime.strptime(form_data['available_until'], '%Y-%m-%d')
        else:
            available_until = None
        
        # Create campaign without avatar first
        campaign = Campaign(
            title=form_data['title'],
            sponsor_id=current_user.id,
            budget=float(form_data['budget']),
            rate_per_1000_views=rate_per_1000_views,  # Используем вычисленный CPM
            custom_views=custom_views,
            custom_payout=custom_payout,
            available_until=available_until,
            requirements=form_data['requirements'],
            categories=categories
        )
        
        # Check for avatar upload
        if 'avatar' in request.files:
            avatar = request.files['avatar']
            if avatar and allowed_file(avatar.filename):
                # Create directory if it doesn't exist
                os.makedirs(CAMPAIGN_UPLOAD_FOLDER, exist_ok=True)
                filename = secure_filename(f"campaign_{datetime.utcnow().strftime('%Y%m%d%H%M%S')}_{avatar.filename}")
                avatar.save(os.path.join(CAMPAIGN_UPLOAD_FOLDER, filename))
                campaign.avatar = filename
        
        db.session.add(campaign)
        db.session.commit()
        flash('Campaign created successfully', 'success')
        return redirect(url_for('routes.sponsor_dashboard'))
    
    # Получаем параметр фильтрации из запроса
    content_filter = request.args.get('content_filter', 'all')
    
    # Загружаем кампании с их контентом
    campaigns = Campaign.query.options(
        joinedload(Campaign.contents).joinedload(Content.user)
    ).filter_by(sponsor_id=current_user.id).all()
    
    # Фильтруем контент в каждой кампании
    if content_filter != 'all':
        for campaign in campaigns:
            campaign.contents = [content for content in campaign.contents if content.status == content_filter]
    
    return render_template('sponsor_dashboard.html', campaigns=campaigns, content_filter=content_filter, form_data=form_data)

def extract_youtube_video_id(url):
    patterns = [
        r'(?:v=|\/)([0-9A-Za-z_-]{11}).*',
        r'youtu\.be\/([0-9A-Za-z_-]{11}).*',
        r'youtube\.com\/shorts\/([0-9A-Za-z_-]{11}).*',
        r'youtube\.com\/embed\/([0-9A-Za-z_-]{11}).*'
    ]
    for pattern in patterns:
        match = re.search(pattern, url)
        if match:
            return match.group(1)
    return None

def get_youtube_views(video_id):
    """Получает количество просмотров видео через YouTube Data API."""
    try:
        api_key = Config.YOUTUBE_API_KEY
        youtube = build('youtube', 'v3', developerKey=api_key)
        response = youtube.videos().list(
            part='statistics',
            id=video_id
        ).execute()
        
        if response['items']:
            views = int(response['items'][0]['statistics']['viewCount'])
            return views
        else:
            return None
    except Exception as e:
        print(f"Error fetching views for video {video_id}: {str(e)}")
        return None

def verify_youtube_ownership(video_id, channel_ids):
    """Проверяет, принадлежит ли видео одному из каналов пользователя, и возвращает информацию о видео."""
    try:
        api_key = Config.YOUTUBE_API_KEY
        youtube = build('youtube', 'v3', developerKey=api_key)
        response = youtube.videos().list(
            part='snippet,statistics',
            id=video_id
        ).execute()
        
        if response['items']:
            video_channel_id = response['items'][0]['snippet']['channelId']
            views = int(response['items'][0]['statistics']['viewCount'])
            if video_channel_id in channel_ids:
                return True, views
            else:
                return False, None
        return False, None
    except Exception as e:
        print(f"Error verifying video ownership for video {video_id}: {str(e)}")
        return False, None

@routes_bp.route('/create_campaign', methods=['GET', 'POST'])
@login_required
def create_campaign():
    if current_user.role != 'sponsor':
        flash('Access denied', 'error')
        return redirect(url_for('routes.sponsor_dashboard'))
    
    form_data = {}
    if request.method == 'POST':
        form_data = {
            'title': request.form.get('title', ''),
            'budget': request.form.get('budget', ''),
            'custom_views': request.form.get('custom_views', ''),
            'custom_payout': request.form.get('custom_payout', ''),
            'available_until': request.form.get('available_until', ''),
            'requirements': request.form.get('requirements', ''),
            'categories': request.form.getlist('categories')
        }
        
        # Проверка на наличие категорий
        if not form_data['categories']:
            flash('Please select at least one category', 'error')
            return render_template('create_campaign.html', form_data=form_data)
        
        try:
            custom_views = int(form_data['custom_views'])
            custom_payout = float(form_data['custom_payout'])
            
            if custom_views <= 0:
                flash('Number of views must be greater than 0', 'error')
                return render_template('create_campaign.html', form_data=form_data)
            
            if custom_payout <= 0:
                flash('Payout must be greater than 0', 'error')
                return render_template('create_campaign.html', form_data=form_data)
            
            # Вычисляем стандартный CPM: (custom_payout / custom_views) * 1000
            rate_per_1000_views = (custom_payout / custom_views) * 1000
            
        except ValueError:
            flash('Custom views and payout must be valid numbers', 'error')
            return render_template('create_campaign.html', form_data=form_data)
        
        categories = validate_categories(','.join(form_data['categories']))
        
        if form_data['available_until']:
            available_until = datetime.strptime(form_data['available_until'], '%Y-%m-%d')
        else:
            available_until = None
        
        # Create campaign without avatar first
        campaign = Campaign(
            title=form_data['title'],
            sponsor_id=current_user.id,
            budget=float(form_data['budget']),
            rate_per_1000_views=rate_per_1000_views,  # Используем вычисленный CPM
            custom_views=custom_views,
            custom_payout=custom_payout,
            available_until=available_until,
            requirements=form_data['requirements'],
            categories=categories
        )
        
        # Check for avatar upload
        if 'avatar' in request.files:
            avatar = request.files['avatar']
            if avatar and allowed_file(avatar.filename):
                # Create directory if it doesn't exist
                os.makedirs(CAMPAIGN_UPLOAD_FOLDER, exist_ok=True)
                filename = secure_filename(f"campaign_{datetime.utcnow().strftime('%Y%m%d%H%M%S')}_{avatar.filename}")
                avatar.save(os.path.join(CAMPAIGN_UPLOAD_FOLDER, filename))
                campaign.avatar = filename
        
        db.session.add(campaign)
        db.session.commit()
        flash('Campaign created successfully', 'success')
        return redirect(url_for('routes.sponsor_dashboard'))
    
    return render_template('create_campaign.html', form_data=form_data)

@routes_bp.route('/submit_content/<int:campaign_id>', methods=['GET', 'POST'])
@login_required
def submit_content(campaign_id):
    if current_user.role != 'creator':
        flash('Access denied', 'error')
        return redirect(url_for('auth.login'))
    
    campaign = Campaign.query.get_or_404(campaign_id)
    
    if request.method == 'POST':
        try:
            content_url = request.form['content_url']
            
            if not current_user.youtube_channels:
                flash('Please link at least one YouTube channel first', 'error')
                return render_template('submit_content.html', campaign=campaign)
            
            video_id = extract_youtube_video_id(content_url)
            if not video_id:
                flash('Invalid YouTube URL', 'error')
                return render_template('submit_content.html', campaign=campaign)
            
            channel_ids = [channel.channel_id for channel in current_user.youtube_channels]
            is_owner, views = verify_youtube_ownership(video_id, channel_ids)
            
            if not is_owner:
                flash('This video does not belong to any of your linked channels', 'error')
                return render_template('submit_content.html', campaign=campaign)
            
            if views is None:
                flash('Could not retrieve video views. Please try again later.', 'error')
                return render_template('submit_content.html', campaign=campaign)
            
            if campaign.available_until and campaign.available_until < datetime.utcnow():
                flash('Campaign is no longer available', 'error')
                return render_template('submit_content.html', campaign=campaign)
            
            # Новая логика: вознаграждение начисляется за каждое достижение порога custom_views
            times_threshold_reached = views // campaign.custom_views  # Сколько раз достигнут порог
            reward = campaign.custom_payout * times_threshold_reached  # Вознаграждение = custom_payout * количество порогов
            
            if times_threshold_reached == 0:
                flash(f'Your video has {views} views, but this campaign requires at least {campaign.custom_views} views to earn a payout.', 'warning')
            
            if reward > campaign.budget:
                flash('Reward exceeds campaign budget', 'error')
                return render_template('submit_content.html', campaign=campaign)
            
            new_content = Content(
                user_id=current_user.id,
                campaign_id=campaign_id,
                title='Submitted Content',
                content_url=content_url,
                views=views,  # Сохраняем фактическое количество просмотров
                reward=reward,
                status='pending'
            )
            db.session.add(new_content)
            db.session.commit()
            
            flash('Content submitted successfully', 'success')
            return redirect(url_for('routes.creator_dashboard'))
        
        except Exception as e:
            flash(f'An error occurred: {str(e)}', 'error')
            return render_template('submit_content.html', campaign=campaign)
    
    return render_template('submit_content.html', campaign=campaign)

@routes_bp.route('/accept_content/<int:content_id>', methods=['POST'])
@login_required
def accept_content(content_id):
    if current_user.role != 'sponsor':
        flash('Access denied', 'error')
        return redirect(url_for('auth.login'))
    
    content = Content.query.get_or_404(content_id)
    campaign = Campaign.query.get_or_404(content.campaign_id)
    
    if campaign.sponsor_id != current_user.id:
        flash('You can only accept content for your own campaigns', 'error')
        return redirect(url_for('routes.sponsor_dashboard'))
    
    # Get BR value from form
    brand_relevance = float(request.form.get('brand_relevance', 1.0))
    if brand_relevance < 0 or brand_relevance > 1:
        flash('Invalid Brand Relevance value', 'error')
        return redirect(url_for('routes.view_content', campaign_id=campaign.id))
    
    # Calculate final reward
    final_reward = content.reward * brand_relevance
    
    if final_reward > campaign.budget:
        flash('Not enough budget to accept this content', 'error')
        content.status = 'rejected'
        db.session.commit()
        return redirect(url_for('routes.view_content', campaign_id=campaign.id))
    
    # Update content with BR and final reward
    content.brand_relevance = brand_relevance
    content.reward = final_reward
    content.status = 'accepted'
    content.comment = request.form.get('comment', '')  # Store comment
    
    creator = User.query.get(content.user_id)
    creator.balance = round(creator.balance + final_reward, 2)
    creator.accepted_content_count += 1
    campaign.budget = round(campaign.budget - final_reward, 2)
    
    db.session.commit()
    
    flash('Content accepted and reward credited', 'success')
    return redirect(url_for('routes.view_content', campaign_id=campaign.id))

@routes_bp.route('/reject_content/<int:content_id>', methods=['POST'])
@login_required
def reject_content(content_id):
    if current_user.role != 'sponsor':
        flash('Access denied', 'error')
        return redirect(url_for('auth.login'))
    
    content = Content.query.get_or_404(content_id)
    campaign = Campaign.query.get_or_404(content.campaign_id)
    
    if campaign.sponsor_id != current_user.id:
        flash('You can only reject content for your own campaigns', 'error')
        return redirect(url_for('routes.sponsor_dashboard'))
    
    content.status = 'rejected'
    content.comment = request.form.get('comment', '')  # Get comment from form
    db.session.commit()
    
    return redirect(url_for('routes.view_content', campaign_id=campaign.id))

@routes_bp.route('/creator_dashboard', methods=['GET'])
@login_required
def creator_dashboard():
    if current_user.role != 'creator':
        flash('Access denied', 'error')
        return redirect(url_for('auth.login'))
    
    current_category = request.args.get('category')
    sort_by = request.args.get('sort', 'cpm')
    
    query = Campaign.query.options(joinedload(Campaign.sponsor)).filter(
        (Campaign.available_until >= datetime.utcnow()) | (Campaign.available_until.is_(None))
    )
    
    if sort_by == 'cpm':
        query = query.order_by(Campaign.rate_per_1000_views.desc())
    elif sort_by == 'budget':
        query = query.order_by(Campaign.budget.desc())
    else:
        query = query.order_by(Campaign.created_at.desc())
    
    campaigns = query.all()
    
    if current_category:
        current_category = current_category.lower()
        campaigns = [
            campaign for campaign in campaigns
            if current_category in (campaign.categories or '').lower().split(',')
        ]
    
    for campaign in campaigns:
        campaign.sponsor_username = campaign.sponsor.username if campaign.sponsor else 'Unknown'
    
    return render_template(
        'creator_dashboard.html',
        campaigns=campaigns,
        current_category=current_category,
        sort_by=sort_by,
        now=datetime.utcnow()  # Pass current datetime to template
    )

@routes_bp.route('/content_history')
@login_required
def content_history():
    if current_user.role != 'creator':
        flash('Access denied', 'error')
        return redirect(url_for('auth.login'))
    
    # Получаем параметр фильтрации из запроса
    status_filter = request.args.get('status_filter', 'all')
    
    # Базовый запрос для получения контента пользователя
    query = Content.query.filter_by(user_id=current_user.id)
    
    # Фильтруем контент по статусу, если выбран конкретный статус
    if status_filter != 'all':
        query = query.filter_by(status=status_filter)
    
    contents = query.all()
    
    # Формируем список для шаблона
    content_history = [
        {
            'id': content.id,
            'content_url': content.content_url,
            'views': content.views,
            'reward': content.reward,
            'status': content.status,
            'campaign_title': Campaign.query.get(content.campaign_id).title,
            'brand_relevance': content.brand_relevance if content.brand_relevance is not None else 1.0,
            'comment': content.comment
        }
        for content in contents
    ]
    
    return render_template('content_history.html', contents=content_history, status_filter=status_filter)

@routes_bp.route('/view_content/<int:campaign_id>')
@login_required
def view_content(campaign_id):
    if current_user.role != 'sponsor':
        flash('Access denied', 'error')
        return redirect(url_for('auth.login'))
    
    campaign = Campaign.query.get_or_404(campaign_id)
    if campaign.sponsor_id != current_user.id:
        flash('You can only view content for your own campaigns', 'error')
        return redirect(url_for('routes.sponsor_dashboard'))
    
    # Get page number from query parameters, default to 1
    page = request.args.get('page', 1, type=int)
    per_page = 10  # Number of items per page
    
    # Get status filter from query parameters
    status_filter = request.args.get('status', 'pending')
    
    # Build query based on status filter
    query = Content.query.options(joinedload(Content.user))
    if status_filter != 'all':
        query = query.filter_by(status=status_filter)
    query = query.filter_by(campaign_id=campaign_id)
    
    # Paginate the results
    pagination = query.paginate(page=page, per_page=per_page, error_out=False)
    contents = pagination.items
    
    contents_with_creators = [
        {
            'id': content.id,
            'content_url': content.content_url,
            'views': content.views,
            'reward': content.reward,
            'creator_id': content.user_id,
            'creator_username': content.user.username,
            'creator_rating': content.user.accepted_content_count,
            'status': content.status,
            'comment': content.comment
        }
        for content in contents
    ]
    
    return render_template('view_content.html', 
                         campaign=campaign, 
                         contents=contents_with_creators,
                         pagination=pagination,
                         status_filter=status_filter)

@routes_bp.route('/delete_campaign/<int:campaign_id>', methods=['POST'])
@login_required
def delete_campaign(campaign_id):
    if current_user.role != 'sponsor':
        flash('Access denied', 'error')
        return redirect(url_for('auth.login'))
    
    campaign = Campaign.query.get_or_404(campaign_id)
    if campaign.sponsor_id != current_user.id:
        flash('You can only delete your own campaigns', 'error')
        return redirect(url_for('routes.sponsor_dashboard'))
    
    Content.query.filter_by(campaign_id=campaign_id).delete()
    db.session.delete(campaign)
    db.session.commit()
    
    flash('Campaign deleted successfully', 'success')
    return redirect(url_for('routes.sponsor_dashboard'))

@routes_bp.route('/edit_profile', methods=['GET', 'POST'])
@login_required
def edit_profile():
    if request.method == 'POST':
        bio = request.form.get('bio')
        avatar = request.files.get('avatar')
        
        current_user.bio = bio
        if avatar and allowed_file(avatar.filename):
            filename = secure_filename(avatar.filename)
            avatar.save(os.path.join(current_app.config['UPLOAD_FOLDER'], filename))
            current_user.avatar = filename
        db.session.commit()
        
        flash('Profile updated successfully', 'success')
        return redirect(url_for('routes.profile', username=current_user.username))
    
    return render_template('edit_profile.html', user=current_user)

@routes_bp.route('/profile/<username>')
@login_required
def profile(username):
    user = User.query.options(joinedload(User.youtube_channels)).filter_by(username=username).first_or_404()
    is_own_profile = (user.id == current_user.id)
    
    if user.role == 'sponsor':
        campaigns = Campaign.query.filter_by(sponsor_id=user.id).all()
    else:
        campaigns = None
    
    return render_template('profile.html', user=user, campaigns=campaigns, is_own_profile=is_own_profile)

@routes_bp.route('/settings', defaults={'tab': 'profile'})
@routes_bp.route('/settings/<tab>')
@login_required
def settings(tab):
    valid_tabs = ['profile', 'account', 'appearance', 'payments', 'transactions']
    if tab not in valid_tabs:
        tab = 'profile'
    
    return render_template('settings.html', active_tab=tab)

@routes_bp.route('/auth/youtube')
@login_required
def youtube_auth():
    if current_user.role != 'creator':
        flash('Access denied', 'error')
        return redirect(url_for('routes.profile', username=current_user.username))
    
    os.environ['OAUTHLIB_INSECURE_TRANSPORT'] = '1'
    flow = InstalledAppFlow.from_client_config(GOOGLE_CLIENT_CONFIG, SCOPES)
    flow.redirect_uri = url_for('routes.youtube_callback', _external=True)
    authorization_url, state = flow.authorization_url(
        access_type='offline',
        include_granted_scopes='true',
        prompt='select_account'
    )
    session['state'] = state
    return redirect(authorization_url)

@routes_bp.route('/auth/youtube/callback')
@login_required
def youtube_callback():
    state = session.get('state')
    flow = InstalledAppFlow.from_client_config(GOOGLE_CLIENT_CONFIG, SCOPES, state=state)
    flow.redirect_uri = url_for('routes.youtube_callback', _external=True)
    flow.fetch_token(authorization_response=request.url)
    
    credentials = flow.credentials
    youtube = build('youtube', 'v3', credentials=credentials)
    channels = youtube.channels().list(part='id,snippet', mine=True).execute()
    
    if channels['items']:
        channel_id = channels['items'][0]['id']
        channel_title = channels['items'][0]['snippet']['title']
        existing_channel = UserYouTubeChannel.query.filter_by(
            user_id=current_user.id,
            channel_id=channel_id
        ).first()
        if not existing_channel:
            new_channel = UserYouTubeChannel(
                user_id=current_user.id,
                channel_id=channel_id,
                channel_title=channel_title
            )
            db.session.add(new_channel)
            db.session.commit()
            flash('YouTube channel linked successfully', 'success')
        else:
            flash('This YouTube channel is already linked to your account', 'warning')
    else:
        flash('Could not link YouTube channel', 'error')
    
    return redirect(url_for('routes.profile', username=current_user.username))