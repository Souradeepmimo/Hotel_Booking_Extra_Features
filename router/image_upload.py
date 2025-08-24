from fastapi import FastAPI, UploadFile, File
import shutil
import os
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
import cloudinary.uploader
from hotel_booking_stripe.task.cloudinary_utils import cloudinary

router = APIRouter(tags=['Image_Upload'])

get_db = database.get_db

@router.post("/rooms/{room_id}/images",status_code=200,response_model=List[schemas.RoomImage])
async def imageupload(room_id:int,db:Session=Depends(get_db),files:List[UploadFile]=File(...),current_user:schemas.User=Depends(oauth2.get_current_user)):
    if current_user.role not in ['owner','admin']:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,detail="user not authenticated")

    room = db.query(models.Room).filter(models.Room.id==room_id).first()

    if not room:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,detail=f"room with id {room_id} not found")
    
    hotel = db.query(models.Hotel).filter(models.Hotel.id==room.hotel_id).first()
    
    if current_user.role == 'owner' and current_user.id != hotel.owner_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,detail="you can only upload images of your own hotel room ")

    image_urls =[]

    for file in files:
        result = cloudinary.uploader.upload(file.file,folder=f"room/{room_id}")
        image_upload = models.RoomImage(room_id=room_id,image_url=result['secure_url'],
        user_id=current_user.id)
        db.add(image_upload)
        image_urls.append(image_upload)
    
    db.commit()
    return image_urls

@router.post("/hotel/{id}/images",status_code=200,response_model=List[schemas.HotelImage])
async def hotelimageupload(id:int,db:Session=Depends(get_db),files:List[UploadFile]=File(...),current_user:schemas.User=Depends(oauth2.get_current_user)):
    if current_user.role not in ['owner','admin']:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,detail="unauthorised user")
    
    hotel = db.query(models.Hotel).filter(models.Hotel.id==id).first()

    if not hotel:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,detail=f"hotel with id {id} not found")
    
    if current_user.role == 'owner' and current_user.id != hotel.owner_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,detail="you can only upload images of your own hotel ")
    
    image_urls=[]

    for file in files:
        result = cloudinary.uploader.upload(file.file,folder=f"hotel with id {id}")
        image_upload = models.HotelImage(user_id=current_user.id,image_url=result['secure_url'],
        hotel_id=id)
        db.add(image_upload)
        image_urls.append(image_upload)
    
    db.commit()

    return image_urls

@router.delete("/roomimages/{image_id}",status_code=200)
def deleteimages(image_id:int,db:Session=Depends(get_db),current_user:schemas.User=Depends(oauth2.get_current_user)):
    if current_user.role not in ['owner','admin']:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,detail="unauthorised access")
    
    room_image = db.query(models.RoomImage).filter(models.RoomImage.id==image_id).first()

    if not room_image:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,detail="room image not found")

    room = db.query(models.Room).filter(models.Room.id==room_image.room_id).first()

    hotel = db.query(models.Hotel).filter(models.Hotel.id==room.hotel_id).first()

    if current_user.role =='owner' and current_user.id !=hotel.owner_id:
         raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,detail="you can only delete images of your own hotel room ")

    db.delete(room_image)
    db.commit()

    return {"Message":"Room Image has been deleted"}

@router.delete("/hotelimages/{image_id}",status_code=200)
def deletehotelimages(image_id:int,db:Session=Depends(get_db),current_user:schemas.User=Depends(oauth2.get_current_user)):
    if current_user.role not in ['admin','owner']:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,detail="unauthorised access")

    hotel_image = db.query(models.HotelImage).filter(models.HotelImage.id==image_id).first()

    if not hotel_image:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,detail=f"hotel image with {image_id} not found")

    
    hotel = db.query(models.Hotel).filter(models.Hotel.id==hotel_image.hotel_id).first()

    if current_user.role =='owner' and current_user.id !=hotel.owner_id:
         raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,detail="you can only delete images of your own hotel")
    
    db.delete(hotel_image)
    db.commit()

    return {"Message":"Hotel Image has been deleted"}







        