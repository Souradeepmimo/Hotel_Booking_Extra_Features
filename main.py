from fastapi import FastAPI,Depends,status,Response,HTTPException
from pydantic import BaseModel
from hotel_booking_stripe import schemas,models,hashing

from hotel_booking_stripe.database import engine, Sessionlocal,get_db
from sqlalchemy.orm import Session
from typing import List

from hotel_booking_stripe.router import admin
from hotel_booking_stripe.router import user
from hotel_booking_stripe.router import authentication
from hotel_booking_stripe.router import booking
from hotel_booking_stripe.router import favourite
from hotel_booking_stripe.router import image_upload
from hotel_booking_stripe.router import messages
from hotel_booking_stripe.router import admin
from hotel_booking_stripe.router import hotels
from hotel_booking_stripe.router import room
from hotel_booking_stripe.router import chatbot
from hotel_booking_stripe.router import requestpassword
from hotel_booking_stripe.router import hotel_qa
from hotel_booking_stripe.router import sentiment_review
from hotel_booking_stripe.router import fake_review
from slowapi import  _rate_limit_exceeded_handler

from slowapi.errors import RateLimitExceeded
from hotel_booking_stripe.utils.limiter_utils import limiter

app = FastAPI()

models.Base.metadata.create_all(engine)

app.state.limiter = limiter

app.include_router(user.router)
app.include_router(hotels.router)
app.include_router(room.router)
app.include_router(booking.router)
app.include_router(admin.router)
app.include_router(chatbot.router)
app.include_router(messages.router)
app.include_router(authentication.router)
app.include_router(requestpassword.router)
app.include_router(image_upload.router)
app.include_router(authentication.router)
app.include_router(favourite.router)
app.include_router(hotel_qa.router)
app.include_router(sentiment_review.router)
app.include_router(fake_review.router)


