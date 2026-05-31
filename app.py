# app.py

from flask import Flask, render_template, request, redirect, url_for, flash, jsonify
from flask_mail import Mail, Message
from database import create_db_and_tables, User, Preference, SentArticle, get_db
from sqlalchemy.orm import selectinload
from config import Config
from datetime import datetime
import logging
import markdown2 

# Import Celery app
from celery_app import celery_app

# Import custom modules
from weather_fetcher import get_weather, get_weather_suggestion
from news_fetcher import get_news_for_interest, get_article_hash 
from summarizer import summarize_digest_and_quote 

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

app = Flask(__name__)
app.config.from_object(Config)

mail = Mail(app)

# Initialize Celery with Flask app context
celery_app.conf.update(app.config)
class ContextTask(celery_app.Task):
    def __call__(self, *args, **kwargs):
        with app.app_context():
            return self.run(*args, **kwargs)
celery_app.Task = ContextTask

# Define available categories globally or fetch from DB if dynamic
AVAILABLE_CATEGORIES = ["Technology", "Politics", "Science", "Business", "Sports", "World News", "Health", "Entertainment"]


# --- Utility Functions ---
def send_email(to_email, subject, template_html):
    """Sends an email using Flask-Mail."""
    try:
        msg = Message(
            subject,
            sender=Config.MAIL_USERNAME,
            recipients=[to_email]
        )
        msg.html = template_html
        mail.send(msg)
        logger.info(f"Email sent successfully to {to_email}")
        return True
    except Exception as e:
        logger.error(f"Failed to send email to {to_email}: {e}", exc_info=True)
        return False

# Removed send_preference_magic_link as per new plan

# --- Routes ---

@app.route('/')
def index():
    # Fetch current weather for the dashboard
    raw_weather_data = get_weather("Bengaluru", "IN") 
    # Ensure raw_weather_data is not None before accessing keys
    if raw_weather_data is None:
        raw_weather_data = {} # Provide an empty dict if fetching failed

    # Extract main weather condition for theme application
    main_condition = raw_weather_data.get('main_condition', 'unknown') # Assuming weather_fetcher returns this
    if not main_condition and raw_weather_data.get('conditions'):
        # Attempt to derive main_condition from conditions if not directly provided
        conditions_lower = raw_weather_data['conditions'].lower()
        if 'clear' in conditions_lower:
            main_condition = 'clear'
        elif 'cloud' in conditions_lower:
            main_condition = 'clouds'
        elif 'rain' in conditions_lower or 'drizzle' in conditions_lower:
            main_condition = 'rain'
        elif 'thunder' in conditions_lower:
            main_condition = 'thunderstorm'
        elif 'snow' in conditions_lower:
            main_condition = 'snow'
        elif 'mist' in conditions_lower or 'fog' in conditions_lower or 'haze' in conditions_lower:
            main_condition = 'mist' # Grouping these for simpler themes
        # Add more conditions as needed

    weather_data_for_template = {
        'city': raw_weather_data.get('city', 'N/A'), 
        'temperature': raw_weather_data.get('temperature', 'N/A'),
        'feels_like': raw_weather_data.get('feels_like', 'N/A'),
        'conditions': raw_weather_data.get('description', 'N/A'), 
        'description': raw_weather_data.get('description', 'N/A'), 
        'icon': raw_weather_data.get('icon', None), 
        'summary': get_weather_suggestion(raw_weather_data),
        'main_condition': main_condition # Pass this to the template
    }

    # Determine greeting based on time of day
    current_hour = datetime.now().hour
    if 5 <= current_hour < 12:
        greeting = "Good Morning!"
    elif 12 <= current_hour < 18:
        greeting = "Good Afternoon!"
    else:
        greeting = "Good Evening!"

    # Pass initial data to the dashboard template
    return render_template('index.html', 
                            available_categories=AVAILABLE_CATEGORIES,
                            weather_data=weather_data_for_template,
                            greeting=greeting,
                            current_date=datetime.now().strftime("%B %d, %Y"))

@app.route('/subscribe', methods=['POST'])
def subscribe():
    db_session = next(get_db())
    email = request.json.get('email', '').strip() 
    selected_categories = request.json.get('categories', []) 

    if not email:
        return jsonify({'status': 'error', 'message': 'Email is required.'}), 400
    
    # If no categories are selected, it means the user wants to unsubscribe or has no preferences
    if not selected_categories:
        # Check if user exists and unsubscribe them if they do
        user = db_session.query(User).filter_by(email=email).first()
        if user:
            user.is_subscribed = False
            user.preferences.clear() # Also clear preferences
            db_session.commit()
            logger.info(f"User {email} unsubscribed and preferences cleared.")
            return jsonify({'status': 'success', 'message': 'You have been unsubscribed and your preferences cleared.'}), 200
        else:
            return jsonify({'status': 'info', 'message': 'Email not found for unsubscription.'}), 200


    user = db_session.query(User).filter_by(email=email).first()

    if user:
        message = 'Your preferences have been updated!'
        user.is_subscribed = True # Ensure they are subscribed if updating
        
        # Clear existing preferences and add new ones
        user.preferences.clear() 
        for category in selected_categories:
            if category in AVAILABLE_CATEGORIES:
                user.preferences.append(Preference(category=category))
        db_session.commit()
        logger.info(f"User {email} preferences updated.")
        return jsonify({'status': 'success', 'message': message}), 200

    else:
        new_user = User(email=email, is_subscribed=True)
        db_session.add(new_user)
        # Add initial preferences for the new user
        for category in selected_categories:
            if category in AVAILABLE_CATEGORIES:
                new_user.preferences.append(Preference(category=category))
        db_session.commit()
        logger.info(f"New user subscribed with preferences: {email}")
        return jsonify({'status': 'success', 'message': 'Successfully subscribed and preferences saved! Your first digest will arrive soon.'}), 201

# NEW: Dedicated GET endpoint for unsubscription from email links
@app.route('/unsubscribe/<email>', methods=['GET'])
def unsubscribe(email):
    db_session = next(get_db())
    user = db_session.query(User).filter_by(email=email).first()
    if user:
        user.is_subscribed = False
        user.preferences.clear()
        db_session.commit()
        flash('You have been successfully unsubscribed from daily digests.', 'success')
        logger.info(f"User {email} unsubscribed via direct link.")
    else:
        flash(f'Email {email} not found or already unsubscribed.', 'info')
        logger.warning(f"Attempted unsubscribe for non-existent or already unsubscribed email: {email}")
    return redirect(url_for('index')) # Redirect back to the main page


# API endpoint to fetch news articles for the dashboard (can be called by JS)
@app.route('/api/news', methods=['GET'])
def api_news():
    db_session = next(get_db())
    category = request.args.get('category') 

    articles = []
    # FIXED: Set deep_scrape_details=True to get more detailed snippets by visiting article pages
    # Also limit max_articles to avoid excessive scraping, especially with deep_scrape_details enabled
    MAX_DISPLAY_ARTICLES = 15 # Limit the number of articles for dashboard display
    
    if category and category.lower() != 'all': 
        articles.extend(get_news_for_interest(category, db_session, max_articles=MAX_DISPLAY_ARTICLES, deep_scrape_details=True))
    else:
        # Fetch news for all available categories, then deduplicate
        # For 'All' news, we might fetch a few from each category to get a mix
        temp_articles = []
        for cat in AVAILABLE_CATEGORIES:
            # Fetch a smaller number per category for 'All' view to keep total reasonable
            temp_articles.extend(get_news_for_interest(cat, db_session, max_articles=5, deep_scrape_details=True)) 
        
        seen_urls = set()
        deduplicated_articles = []
        for article in temp_articles:
            if article.get('url') and article.get('url') not in seen_urls:
                deduplicated_articles.append(article)
                seen_urls.add(article.get('url'))
            else:
                logger.debug(f"Skipping duplicate article (hash already seen): {article.get('title', 'N/A')}")
        articles = deduplicated_articles
    
    # Final limit for articles displayed on the dashboard
    articles = articles[:MAX_DISPLAY_ARTICLES] 

    # Ensure articles have a default image if not present (though images are currently ignored in HTML)
    for article in articles:
        if not article.get('image'):
            article['image'] = "https://placehold.co/400x200/cccccc/333333?text=News"

    return jsonify(articles)


# NOTE: Saved articles feature is planned for a future release (requires user authentication).


# This function is used by the Celery task to format the news summary for emails.
# It's not directly used by the dashboard HTML.
def format_news_summary_section_markdown(categorized_news_summary: dict) -> str:
    """
    Formats only the 'Top News Today' summary section into a Markdown string.
    
    Args:
        categorized_news_summary (dict): A dictionary where keys are category names (str)
                                         and values are lists of individual summary points (str).
    
    Returns:
        str: A Markdown formatted string for the news summary section.
    """
    summary_output_lines = []

    for category, summaries in categorized_news_summary.items():
        if summaries: 
            summary_output_lines.append(f"* **{category}:**") 
            for summary_point in summaries:
                summary_output_lines.append(f"     * {summary_point.strip()}") 
            summary_output_lines.append("") 

    return "\n".join(summary_output_lines)

# --- Celery Tasks ---
# Keep this as it handles the email digest sending based on user preferences.
# The user's interaction point for preferences is just different.

@celery_app.task(bind=True, max_retries=3, default_retry_delay=300)
def send_all_subscribed_digests_task(self):
    """
    Celery task to fetch news and send personalized digests to all subscribed users.
    Now structured as a "Personal Assistant" email.
    """
    with app.app_context():
        logger.info(f"--- Celery task starting daily digest sending at {datetime.now()} ---")
        db_session = next(get_db())

        try:
            # 1. Fetch Weather Data (for a default location)
            raw_weather_data = get_weather("Bengaluru", "IN") 
            # Ensure raw_weather_data is not None before accessing keys
            if raw_weather_data is None:
                raw_weather_data = {} # Provide an empty dict if fetching failed

            weather_data_for_template = {
                'city':"Bengaluru",
                'temperature': raw_weather_data.get('temperature', 'N/A'),
                'feels_like': raw_weather_data.get('feels_like', 'N/A'),
                'conditions': raw_weather_data.get('description', 'N/A'), 
                'summary': get_weather_suggestion(raw_weather_data) 
            }

            subscribed_users = db_session.query(User).options(
                selectinload(User.preferences),
                selectinload(User.sent_articles)
            ).filter_by(is_subscribed=True).all()

            if not subscribed_users:
                logger.info("No active subscribers found.")
                return

            for user in subscribed_users:
                logger.info(f"Processing digest for: {user.email}")
                
                all_raw_articles = []
                user_preferences = [p.category for p in user.preferences]
                if not user_preferences:
                    logger.info(f"User {user.email} has no preferences set. Skipping digest.")
                    continue

                for preference_category in user_preferences:
                    # For email digests, we can afford to deep scrape more articles per user
                    all_raw_articles.extend(get_news_for_interest(preference_category, db_session, max_articles=10, deep_scrape_details=True)) 
                
                sendable_articles = [] 
                new_sent_articles_to_record = []
                sent_article_hashes = {sa.article_hash for sa in user.sent_articles}

                deduplicated_sendable_articles = []
                seen_hashes_for_this_digest = set()
                for article in all_raw_articles:
                    article_url = article.get('url')
                    article_title = article.get('title')
                    article_snippet = article.get('snippet')
                    
                    if not article_url or not article_title or not article_snippet:
                        logger.warning(f"Skipping article due to missing URL, title or snippet: {article.get('title', 'N/A')}")
                        continue

                    article_hash = get_article_hash(article_url)
                    
                    if article_hash not in sent_article_hashes and article_hash not in seen_hashes_for_this_digest:
                        deduplicated_sendable_articles.append(article)
                        new_sent_articles_to_record.append(SentArticle(user_id=user.id, article_hash=article_hash))
                        seen_hashes_for_this_digest.add(article_hash)
                    else:
                        logger.debug(f"[-] Skipping previously sent or duplicate article for {user.email}: {article_title}")
                
                sendable_articles = deduplicated_sendable_articles 

                if sendable_articles:
                    motivational_quote, categorized_news_summary = \
                        summarize_digest_and_quote(
                            [{'title': a['title'], 'snippet': a['snippet'], 'url': a['url']} for a in sendable_articles]
                        )

                    news_summary_markdown = format_news_summary_section_markdown(categorized_news_summary)
                    formatted_news_summary_html = markdown2.markdown(news_summary_markdown, extras=["fenced-code-blocks", "tables", "footnotes"])

                    if new_sent_articles_to_record:
                        db_session.add_all(new_sent_articles_to_record)

                    # FIXED: Changed to the new 'unsubscribe' endpoint
                    unsubscribe_link = url_for('unsubscribe', email=user.email, _external=True)
                    
                    try:
                        email_body_html = render_template('email_digest.html',
                                                          user_email=user.email,
                                                          current_date=datetime.now().strftime("%B %d, %Y"),
                                                          weather_data=weather_data_for_template,
                                                          weather_suggestion=weather_data_for_template['summary'],
                                                          motivational_quote=motivational_quote,
                                                          formatted_news_summary_html=formatted_news_summary_html,
                                                          articles=sendable_articles, 
                                                          unsubscribe_link=unsubscribe_link
                                                         )

                        send_email(user.email, "📰 Your Daily News Digest", email_body_html)
                        db_session.commit()
                        logger.info(f"Successfully sent digest to {user.email} and recorded sent articles.")
                    except Exception as email_err:
                        logger.error(f"Failed to send email to {user.email}: {email_err}", exc_info=True)
                        db_session.rollback()
                else:
                    logger.info(f"No new articles found or relevant content for {user.email} for this digest. Skipping email.")
            
            logger.info("All daily digests processed and sent (if new articles found).")

        except Exception as e:
            logger.critical(f"[CRITICAL ERROR] Celery task failed to send daily digests: {e}", exc_info=True)
            db_session.rollback()
            try:
                self.retry(exc=e)
            except self.MaxRetriesExceededError:
                logger.error(f"Max retries exceeded for task {self.request.id}. Giving up.")
        finally:
            db_session.close()
        logger.info(f"--- Celery task finished at {datetime.now()} ---")


if __name__ == '__main__':
    with app.app_context():
        create_db_and_tables() 
        logger.info("Database tables (if any) ensured to be created on application startup.")

    app.run(debug=True)
