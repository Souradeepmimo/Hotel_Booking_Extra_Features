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
from sqlalchemy.orm import joinedload

router = APIRouter(tags=['Room'])

get_db = database.get_db


@router.post("/filterrooms",status_code=200,response_model=List[schemas.RoomsOut])
def filter_rooms(filters:dict,db:Session=Depends(get_db)):
    query = db.query(models.Room).join(models.Hotel)

    #if filters.get("title"):
     #   query = query.filter(models.Hotel.title.ilike(f"%{filters['title']}%"))

    if filters.get("city"):
        query = query.filter(models.Hotel.city.ilike(f"%{filters['city']}%"))
    
    if filters.get("country"):
        query = query.filter(models.Hotel.country.ilike(f"%{filters['country']}%"))
    
    #query_room = db.query(models.Room)

    if filters.get("room_type"):
        query = query.filter(models.Room.room_type.ilike(f"%{filters['room_type']}%"))
    
    if filters.get("bed_type"):
        query = query.filter(models.Room.bed_type.ilike(f"%{filters['bed_type']}%"))
    
    if filters.get("price_per_night"):
        query = query.filter(models.Room.price_per_night <= filters['price_per_night'])

    query = query.options(joinedload(models.Room.hotel))   
    
    print("query  running now")
    result = query.all()
    print("result=",result)

    if not result:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,detail="no hotel found")
    
    return jsonable_encoder(result)

@router.post("/hotels/{id}/rooms",status_code=status.HTTP_201_CREATED,response_model=schemas.ShowRoom)
def addroom(request:schemas.Room,id:int,db:Session=Depends(get_db),current_user:schemas.User=Depends(oauth2.get_current_user)):
    if current_user.role not in ['owner','admin']:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,detail="unauthorised access")

    hotel  = db.query(models.Hotel).filter(models.Hotel.id==id).first()

    if not hotel:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,detail=f"hotel with id {id} not found")

    if current_user.role =='owner' and current_user.id != hotel.owner_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,detail="you can only add rooms to you own hotel") 
    
    add_room = models.Room(hotel_id=id,title=request.title,description=request.description,
    price_per_night=request.price_per_night,max_guests=request.max_guests,
    bed_type=request.bed_type,room_type=request.room_type,
    availability_status=request.availability_status)

    db.add(add_room)
    db.commit()
    db.refresh(add_room)

    return add_room


@router.get("/hotels/{id}/rooms",status_code=200,response_model=List[schemas.RoomDetails])
def hotelrooms(id:int,db:Session=Depends(get_db)):

    cache_key = f"hotel_room_{id}"
    cache_room = redis_client.get(cache_key)

    if cache_room:
        print("serving rooms from redis cache")
        return json.loads(cache_room)

    hotel = db.query(models.Hotel).filter(models.Hotel.id==id).first()

    if not hotel:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,detail=f"Hotel with id {id} not found")
    
    all_rooms = db.query(models.Room).filter(models.Room.hotel_id==id).all()

    if not all_rooms:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,detail="rooms not found for this hotel")
    
    room_redis = [schemas.RoomDetails.from_orm(room).model_dump() for room in all_rooms]
    redis_client.setex(cache_key,60,json.dumps(jsonable_encoder(room_redis)))

    return room_redis

@router.get("/rooms/{id}",status_code=200,response_model=schemas.RoomDetails)
def getrooms(id:int,db:Session=Depends(get_db)):
  
    cache_key = f"room_{id}"
    cache_room =  redis_client.get(cache_key)

    if cache_room:
        print("serving room details from redis cache")
        return json.loads(cache_room)

    room = db.query(models.Room).filter(models.Room.id==id).first()

    if not room:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,detail=f"room not found")

    room_redis = schemas.RoomDetails.from_orm(room).model_dump()
    redis_client.setex(cache_key,60,json.dumps(jsonable_encoder(room_redis)))

    return room_redis

@router.put("/updaterooms/{id}",status_code=status.HTTP_202_ACCEPTED,response_model=schemas.ShowRoom)
def updateroomsnew(request:schemas.UpdateRoom,id:int,db:Session=Depends(get_db),current_user:schemas.User=Depends(oauth2.get_current_user)):
    if current_user.role not in ['owner','admin']:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,detail="unauthorised access")
    
    room = db.query(models.Room).filter(models.Room.id==id).first()

    if not room:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,detail=f"room with id {id} not found")

    hotel = db.query(models.Hotel).filter(models.Hotel.id==room.hotel_id).first()

    if current_user.role =='owner' and current_user.id != hotel.owner_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,detail="you can only edit your own hotel rooms")


    if request.title:
        room.title = request.title 
    
    if request.description:
        room.description = request.description  

    if request.max_guests:
        room.max_guests = request.max_guests

    if request.bed_type:
        room.bed_type = request.bed_type

    if request.room_type:
        room.room_type = request.room_type
    
    if request.availability_status:
        room.availability_status = request.availability_status
    
    db.commit()

    redis_client.delete(f"room_{id}")
    redis_client.delete(f"hotel_room_{room.hotel_id}")
    
    return room
    

@router.delete("/deleterooms/{id}",status_code=200)
def deleterooms(id:int,db:Session=Depends(get_db),current_user:schemas.User=Depends(oauth2.get_current_user)):
    if current_user.role not in ['owner','admin']:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,detail="unauthorised access")
    
    room = db.query(models.Room).filter(models.Room.id==id).first()

    if not room:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,detail=f"room with id {id} not found")

    hotel = db.query(models.Hotel).filter(models.Hotel.id==room.hotel_id).first()

    if current_user.role =="owner" and current_user.id !=hotel.owner_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,detail=f"you can only delete your own hotel room")
    
    redis_client.delete(f"room_{id}")
    redis_client.delete(f"hotel_room_{room.hotel_id}")

    db.delete(room)
    db.commit()

    return {"Message":"Room has been deleted"}
    

