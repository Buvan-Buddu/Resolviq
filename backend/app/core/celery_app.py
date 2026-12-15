from celery import Celery

from app.core.config import settings

celery_app = Celery(
    "resolviq",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
    include=["app.tasks.financial_tasks", "app.tasks.sla_tasks", "app.tasks.notification_tasks"],
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    broker_connection_retry_on_startup=True,
    beat_schedule={
        "sla-monitoring-every-15-minutes": {
            "task": "resolviq.monitor_sla_deadlines",
            "schedule": 900.0,
        },
    },
)
