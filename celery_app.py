
from celery import Celery

celery_app = Celery(
    "hotel_booking_stripe_tasks",
    broker="redis://localhost:6379/0",       
    backend="redis://localhost:6379/0" ,
    include=[
        "hotel_booking_stripe.task.sms_utils","hotel_booking_stripe.task.email_utils"
    ]     
)


celery_app.autodiscover_tasks([
    "hotel_booking_stripe.task.email_utils",
    "hotel_booking_stripe.task.sms_utils"
])
