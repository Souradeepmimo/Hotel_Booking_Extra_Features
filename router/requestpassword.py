from fastapi import APIRouter, Depends, status, HTTPException, BackgroundTasks,Request
from sqlalchemy.orm import Session
from hotel_booking_stripe import database, schemas, models,hashing
from hotel_booking_stripe.task.email_utils import send_email
from datetime import timedelta
from hotel_booking_stripe.router import oauth2,token
from hotel_booking_stripe.router.token import verifyToken
from slowapi.util import get_remote_address
from slowapi import Limiter
from slowapi.errors import RateLimitExceeded
from slowapi.extension import Limiter as LimiterExtension
from fastapi import Request

from hotel_booking.utils.limiter_utils import limiter

router  = APIRouter(tags=['ResetPassword'])

get_db = database.get_db

@router.post("/passwordresetrequest")
@limiter.limit("2/minute")
def passwordresetrequest(request:Request,body:schemas.RequestResetPassword,background_tasks:BackgroundTasks,db:Session=Depends(get_db)):

    user = db.query(models.User).filter(models.User.email==body.email).first()

    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,detail="user not found")
    
    reset_token = token.create_access_token(data={'sub':user.email})
    reset_link = f"http://localhost:8000/reset-password?token={reset_token}"
    subject = "🔑 Password Reset Request"
    content = f"""
        Hi {user.username},

        You requested a password reset. Click the link below to reset your password:

        {reset_link}

        This link is valid for 15 minutes. If you did not request this, please ignore this email.

        - Team Booking.com
        """
    send_email.delay(user.email,subject,content)
    return {"Message":"Password reset link sent to your email"}


@router.post("/reset-password")
def resetpassowrd(token:str,request:schemas.ResetPassword,db:Session=Depends(get_db)):
    credentials_exception =  HTTPException(status_code=status.HTTP_404_NOT_FOUND,
    detail="Could not validate credentials")

    try:
        token_data = verifyToken(token,credentials_exception)
        
    except:
         raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,detail="user not found")

    user = db.query(models.User).filter(models.User.email==token_data.email).first()

    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,detail="user not found")

    hashed_password = hashing.Hash.bcrypt(request.new_password)

    user.password = hashed_password

    db.commit()

    return {"Message":"Password Reset Successfull"}


