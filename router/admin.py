from fastapi import APIRouter,Depends,status,Response,HTTPException
from hotel_booking_stripe import database,schemas,models,hashing
from sqlalchemy.orm import Session
from typing import List
from hotel_booking_stripe.router import oauth2
from hotel_booking_stripe.redis_client import redis_client
import json
from fastapi.encoders import jsonable_encoder
from sqlalchemy import or_

router = APIRouter(tags=['AdminPanel'])

get_db = database.get_db

@router.get("/users",status_code=200,response_model=List[schemas.ShowUser])
def getuser(db:Session=Depends(get_db),current_user:schemas.User=Depends(oauth2.get_current_user)):
    if current_user.role !="admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,detail=f"unauthorised access")

    cache_users = redis_client.get("all_users")

    if cache_users:
        print("serving all users from redis cache")
        return json.loads(cache_users)
    
    all_users = db.query(models.User).filter(or_(models.User.role=='guest',models.User.role=='owner')).all()

    if not all_users:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,detail="no user found")

    user_redis = [schemas.ShowUser.from_orm(user).model_dump() for user in all_users]
    redis_client.setex("all_users",60,json.dumps(jsonable_encoder(user_redis)))

    #for user in all_users:
     #   user_data = schemas.ShowUser.from_orm(user).model_dump()
   # if user.role == "owner":
     #   hotel_bookings = []
     #   for hotel in user.hotel:
     #       hotel_bookings.extend(hotel.booking)
    #    user_data["booking"] = hotel_bookings
  #  user_redis.append(user_data)

    return user_redis

@router.get("/getuser/{id}",status_code=200,response_model=schemas.ShowUser)
def getuser(id:int,db:Session=Depends(get_db),current_user:schemas.User=Depends(oauth2.get_current_user)):
    if current_user.role not in ['admin','owner']:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,detail='unauthorised access')

    cache_key = f"user_{id}"
    cache_user = redis_client.get(cache_key)
    if cache_user:
        print("serving user from redis cache")
        return json.loads(cache_user)
    
    user = db.query(models.User).filter(models.User.id==id).first()

    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,detail=f"user with {id} not found")

    user_redis = schemas.ShowUser.from_orm(user).model_dump()
    redis_client.setex(cache_key,60,json.dumps(jsonable_encoder(user_redis)))

    return user_redis

@router.patch("/updateuserrole/{id}",status_code=status.HTTP_202_ACCEPTED,response_model=schemas.ShowUser)
def updateusers(request:schemas.UserRole,id:int,db:Session=Depends(get_db),current_user:schemas.User=Depends(oauth2.get_current_user)):
    if current_user.role !='admin':
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,detail='unauthorised access')
    
    user = db.query(models.User).filter(models.User.id==id).first()

    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,detail=f"user with {id} not found")

    if request.role:
        user.role = request.role 

    db.commit()

    redis_client.delete(f"user_{id}")
    redis_client.delete("all_users")

    return user

@router.delete("/deleteuser/{id}",status_code=200)
def deleteuser(id:int,db:Session=Depends(get_db),current_user:schemas.User=Depends(oauth2.get_current_user)):
    if current_user.role !='admin':
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,detail="unauthorised access")

    user = db.query(models.User).filter(models.User.id==id).first()

    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,detail=f'user with {id} not found')

    db.delete(user)
    db.commit()

    redis_client.delete(f"user_{id}")
    redis_client.delete("all_users")

    return {"Message":"User has been deleted"}