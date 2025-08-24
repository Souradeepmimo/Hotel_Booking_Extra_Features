from fastapi import APIRouter,Depends,status,Response,HTTPException
from hotel_booking_stripe import database,schemas,models,hashing
from sqlalchemy.orm import Session
from typing import List
from hotel_booking_stripe.router import oauth2
from hotel_booking_stripe.redis_client import redis_client
import json
from fastapi.encoders import jsonable_encoder


router = APIRouter(tags=['Hotel'])

get_db = database.get_db

@router.get("/getallhotels",status_code=200,response_model=List[schemas.ShowHotel])
def getallhotels(db:Session=Depends(get_db)):
    cache_hotel = redis_client.get("all_hotels")

    if cache_hotel:
        print("Serving from redis cache")
        return json.loads(cache_hotel)

    hotels = db.query(models.Hotel).all()

    if not hotels:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,detail="no hotels found")

    hotel_list = [schemas.ShowHotel.from_orm(hotel).model_dump() for hotel in hotels]
    redis_client.setex("all_hotels",60,json.dumps(jsonable_encoder(hotel_list)))
    
    return hotel_list

@router.get("/hotels/{id}",status_code=200,response_model=schemas.ShowHotel)
def hotels(id:int,db:Session=Depends(get_db)):
   # if current_user.role !='user':
       # raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,detail="unauthorised access")

    cache_key = f"hotels_{id}"

    cache_hotel = redis_client.get(cache_key)

    if cache_hotel:
        print("Serving hotel from redis cache ")
        return json.loads(cache_hotel)


    hotel = db.query(models.Hotel).filter(models.Hotel.id==id).first()

    if not hotel:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,detail=f"hotel with id {id} not found")

    hotel_redis = schemas.ShowHotel.from_orm(hotel).model_dump()
    redis_client.setex(cache_key,60,json.dumps(jsonable_encoder(hotel_redis)))

    return hotel_redis

@router.post("/posthotel",status_code=status.HTTP_201_CREATED,response_model=schemas.ResHotel)
def posthotel(request:schemas.Hotel,db:Session=Depends(get_db),current_user:schemas.User=Depends(oauth2.get_current_user)):
    print(current_user.username)
    if current_user.role not in ['owner','admin']:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,detail=f'unauthorised access')

    existing_hotel = db.query(models.Hotel).filter(models.Hotel.name==request.name).first()

    if existing_hotel:
        raise HTTPException(status_code = status.HTTP_409_CONFLICT,detail=f" hotel named {existing_hotel.name} already exist")
    
    new_hotel = models.Hotel(name=request.name,owner_id=current_user.id,
    description=request.description,address=request.address,city=request.city,
    country=request.country,amenities=request.amenities)

    db.add(new_hotel)
    db.commit()
    db.refresh(new_hotel)

    return new_hotel

@router.put("/updatehotel/{id}",status_code=status.HTTP_202_ACCEPTED,response_model=schemas.ShowHotel)
def updatehotel(id:int,request:schemas.Hotel,db:Session=Depends(get_db),current_user:schemas.User=Depends(oauth2.get_current_user)):
    if current_user.role not in ['owner','admin']:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,detail="unauthorised access")
    
    hotel = db.query(models.Hotel).filter(models.Hotel.id==id).first()

    if not hotel:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,detail=f"hotel with {id} not found")


    if current_user.role =='owner' and current_user.id!=hotel.owner_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,detail='you can only update your own owned hotel ')

   
    if request.name:
        hotel.name = request.name
    
    if request.description:
        hotel.description = request.description
    
    if request.address:
        hotel.address = request.address

    if request.city:
        hotel.city = request.city
    
    if request.country:
        hotel.country = request.country
    
    if request.amenities:
        hotel.amenities = request.amenities
    
    db.commit()
    redis_client.delete(f"hotels_{id}")
    redis_client.delete("all_hotels")

    return hotel

@router.delete("/deletehotel/{id}",status_code=200)
def deletehotel(id:int,db:Session=Depends(get_db),current_user:schemas.User=Depends(oauth2.get_current_user)):
    if current_user.role not in ['owner','admin']:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,detail="unauthorised access")

    hotel = db.query(models.Hotel).filter(models.Hotel.id==id).first()
    if not hotel:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,detail=f"hotel with id {id} not found")

    if current_user.role=='owner' and current_user.id !=hotel.owner_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,detail='you can only delete your own owned hotel')

    
    db.delete(hotel)
    db.commit()

    redis_client.delete(f"hotels_{id}")
    redis_client.delete("all_hotels")


    return {"Message":"Hotel Deleted"}