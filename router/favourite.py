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

router = APIRouter(tags=['Favourites'])
get_db = database.get_db

@router.post("/addwishlist/{room_id}",status_code=status.HTTP_201_CREATED,response_model=schemas.ShowFavourites)
def addwishlist(room_id:int,db:Session=Depends(get_db),current_user:schemas.User=Depends(oauth2.get_current_user)):
    if current_user.role !='guest':
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,detail="guests can only add to wishlist")
    
    room =  db.query(models.Room).filter(models.Room.id==room_id).first()

    if not room:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,detail=f"room with id {room_id} not found")
    
    existing_favourites = db.query(models.Favourites).filter(models.Favourites.room_id==room_id
    ,models.Favourites.guest_id==current_user.id).first()

    if existing_favourites:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT,detail="Room already added to your wishlist")

    favourites = models.Favourites(guest_id=current_user.id,room_id=room_id)

    db.add(favourites)
    db.commit()
    db.refresh(favourites)

    return favourites

@router.get("/getwishlist",status_code=200,response_model=List[schemas.ShowFavourites])
def getwishlistnew(db:Session=Depends(get_db),current_user:schemas.User=Depends(oauth2.get_current_user)):
    if current_user.role !='guest':
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,detail="unauthorised access")

    cache_wishlist = redis_client.get("all_wishlist")
    if cache_wishlist:
        print("serving from redis cache")
        return json.loads(cache_wishlist)

    wishlist = db.query(models.Favourites).filter(models.Favourites.guest_id==current_user.id).all()

    if not wishlist:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,detail= "no rooms found in wishlist for this user")
        
    favourites_list = [schemas.ShowFavourites.from_orm(wish).model_dump() for wish in wishlist]
    redis_client.setex("all_wishlist",60,json.dumps(jsonable_encoder(favourites_list)))    

    return favourites_list

@router.delete("/deletewishlist/{room_id}",status_code=200)
def deletewishlist(room_id:int,db:Session=Depends(get_db),current_user:schemas.User=Depends(oauth2.get_current_user)):
    if current_user.role !='guest':
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,detail="unauthorised access")

    #room = db.query(models.Room).filter(models.Room.id==room_id).first()

    #if not room:
       # raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,detail=f"room with id {room_id} not found")

    wishlist = db.query(models.Favourites).filter(models.Favourites.room_id==room_id,
    models.Favourites.guest_id==current_user.id).first()

    if not wishlist:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,detail="no rooms in  wishlist found for this user")
    
    if  wishlist.guest_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,detail="you can delete your own wishlist only")

    db.delete(wishlist)
    db.commit()

    return {"Message":"Wishlist has been deleted"}