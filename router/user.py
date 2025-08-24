from fastapi import APIRouter,Depends,status,Response,HTTPException
from hotel_booking_stripe import database,schemas,models,hashing
from sqlalchemy.orm import Session
from typing import List
from hotel_booking_stripe.router import oauth2
from hotel_booking_stripe.redis_client import redis_client
from hotel_booking_stripe.task.email_utils import  send_email
from hotel_booking_stripe.task.sms_utils import send_sms
import json
from fastapi.encoders import jsonable_encoder

router = APIRouter(tags=['User'])

get_db = database.get_db

@router.post("/register",status_code=status.HTTP_201_CREATED,response_model= schemas.ShowUser)
def register(request:schemas.User,db:Session=Depends(get_db)):
    existing_user = db.query(models.User).filter(models.User.email==request.email).first()

    if existing_user:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT,detail=f"user named {existing_user.username} already exist")

    hashed_password = hashing.Hash.bcrypt(request.password)

    user = models.User(username=request.username,email=request.email,phoneNumber=request.phoneNumber,
    password=hashed_password,role=request.role)

    db.add(user)
    db.commit()
    db.refresh(user)

    try:
        send_email.delay(
            receiver = request.email,
            subject = "Welcome to Star Booking App" ,
            content = f"""Hi {request.username},

                    Thank you for registering as {request.role} at Star Hotel! 

                    You can now log in and start booking for rooms.

                    Best regards,  
                    Star Booking App"""
        )
    except Exception as e:
        print(f"cannot send email {e}")

    return user


@router.put("/updateuser",status_code=status.HTTP_202_ACCEPTED,response_model=schemas.ShowUser)
def updateuser(request:schemas.UpdateUser,db:Session=Depends(get_db),current_user:schemas.User=Depends(oauth2.get_current_user)):

    user = db.query(models.User).filter(models.User.id==current_user.id).first()

    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,detail="user not found")

    if request.email:
        existing_email = db.query(models.User).filter(models.User.email==request.email,
        models.User.id!=current_user.id).first()

        if existing_email:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT,detail="provide a different mail as this already taken")

        user.email = request.email
    
    if request.username:
        user.username = request.username

  
    
    if request.phoneNumber:
        user.phoneNumber = request.phoneNumber
    
    db.commit()

    return user

@router.delete("/deleteuser",status_code=200)
def deleteuser(db:Session=Depends(get_db),current_user:schemas.User=Depends(oauth2.get_current_user)):
    user= db.query(models.User).filter(models.User.id==current_user.id).first()

    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,detail="user not found")

    db.delete(user)
    db.commit()
    
    return {"Message":"User has been deleted "}


    