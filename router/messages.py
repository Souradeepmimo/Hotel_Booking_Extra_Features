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

router = APIRouter(tags=['Messages'])

get_db = database.get_db

@router.post("/postmessages",status_code=200,response_model=schemas.ShowMessages)
def postmessages(request:schemas.Messages,db:Session=Depends(get_db),current_user:schemas.User=Depends(oauth2.get_current_user)):
    if current_user.role !='guest':
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,detail="unauthorised access")

    
    room = db.query(models.Room).filter(models.Room.id==request.room_id).first()

    if not room:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,detail="room not found") 

    hotel = db.query(models.Hotel).filter(models.Hotel.id==room.hotel_id).first()

    if not hotel:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,detail="hotel not found")
    
    new_message = models.Messages(sender_id=current_user.id,hotel_id=hotel.id,room_id=request.room_id,
    message=request.message)

    db.add(new_message)
    db.commit()
    db.refresh(new_message)

    owner = db.query(models.User).filter(models.User.id==hotel.owner_id).first()
    if owner and hasattr(owner, "email") and owner.email:
        try:
            send_email.delay(
                receiver=owner.email,
                subject = "You have a New from Star Booking App",
                content = f"""{current_user.username} sent a new message {request.message} {room.title} at {hotel.name}"""
            )
        except Exception as e:
            print(f"cannot send email {e}")

    return new_message

@router.get("/messagesbyadmin",status_code=200,response_model=List[schemas.ShowMessages])
def messagesbyadmin(db:Session=Depends(get_db),current_user:schemas.User=Depends(oauth2.get_current_user)):
    if current_user.role !='admin':
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,detail="unauthorised access")

    cache_messages = redis_client.get("all_messages")

    if cache_messages:
        print("Serving messages from redis cache")
        return json.loads(cache_messages)

    all_messages = db.query(models.Messages).all()

    if not all_messages:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,detail="no message found")

    messages_redis = [schemas.ShowMessages.from_orm(message).model_dump() for message in all_messages]
    redis_client.setex("all_messages",60,json.dumps(jsonable_encoder(messages_redis)))

    return messages_redis

@router.get("/messages/me",status_code=200,response_model=List[schemas.ShowMessages])
def messagesbyme(db:Session=Depends(get_db),current_user:schemas.User=Depends(oauth2.get_current_user)):

    cache_key = f"messages_{current_user.id}"
    cache_messages = redis_client.get(cache_key)
    if cache_messages:
        print("Serving Message from redis cache")
        return json.loads(cache_messages)
    
    all_messages = db.query(models.Messages).filter(models.Messages.sender_id==current_user.id).all()

    if not all_messages:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,detail='no messages found')

    messages_redis = [schemas.ShowMessages.from_orm(message).model_dump() for message in all_messages]
    redis_client.setex(cache_key,60,json.dumps(jsonable_encoder(messages_redis)))

    return messages_redis

@router.get("/messages/hotel/{id}",status_code=200,response_model=List[schemas.ShowMessages])
def hotelmessages(id:int,db:Session=Depends(get_db),current_user:schemas.User=Depends(oauth2.get_current_user)):
    if current_user.role not in ['owner', 'admin']:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,detail="unauthorised access")

    hotel = db.query(models.Hotel).filter(models.Hotel.id==id).first()

    if not hotel:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,detail=f"hotel with id {id} not found")
    
    if current_user.role =="owner" and current_user.id!=hotel.owner_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,detail="you cannot view the messages of  hotels that you dont own")

    cache_key = f"hotel_messages_{id}"
    cache_messages = redis_client.get(cache_key)
    if cache_messages:
        print("serving messages from redis cache")
        return json.loads(cache_messages)
    
    hotel_messages = db.query(models.Messages).filter(models.Messages.hotel_id==id).all()

    if not hotel_messages:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,detail=f"no messages found for this hotel")

    

    messages_redis = [schemas.ShowMessages.from_orm(message).model_dump() for message in hotel_messages]
    redis_client.setex(cache_key,60,json.dumps(messages_redis))

    return messages_redis

@router.delete("/messagesdelete/{id}",status_code=200)
def messagesdelete(id:int,db:Session=Depends(get_db),current_user:schemas.User=Depends(oauth2.get_current_user)):
    message = db.query(models.Messages).filter(models.Messages.id==id).first()

    if not message:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,detail=f"no message found with id {id}")

    if message.sender_id!=current_user.id:
        raise HTTPException(status_code = status.HTTP_403_FORBIDDEN,detail=f"you can only delete your own message")
    
    db.delete(message)
    db.commit()
    
    redis_client.delete(f"messages_{current_user.id}")

    return {"Message":"Message has been deleted"}

