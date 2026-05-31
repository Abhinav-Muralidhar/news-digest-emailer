from celery import Celery
from config import Config
from celery.schedules import crontab


def make_celery(app_name=__name__):
    return Celery(
        app_name,
        broker=Config.CELERY_BROKER_URL,
        backend=Config.CELERY_RESULT_BACKEND
    )

celery_app = make_celery()

# Optional: Configure Celery Beat to run the task periodically
celery_app.conf.beat_schedule = {
    'send-daily-digests': {
        'task': 'app.send_all_subscribed_digests_task',
        'schedule': crontab(minute='*/5'), # This means every 5 minutes
            'args': (),
    },
}
celery_app.conf.timezone = 'Asia/Kolkata' # Or your desired timezone
celery_app.autodiscover_tasks(['app'])