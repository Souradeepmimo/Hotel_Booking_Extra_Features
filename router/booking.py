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

router = APIRouter(tags=['Booking'])

get_db = database.get_db

@router.post("/createbookings",status_code=status.HTTP_201_CREATED,response_model=schemas.ShowBooking)
def createbookings(request:schemas.Booking,db:Session=Depends(get_db),current_user:schemas.User=Depends(oauth2.get_current_user)):

    if current_user.role !='guest':
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,detail="unauthorised access")
    
    existing_booking =  db.query(models.Booking).filter(models.Booking.guest_id==current_user.id,
    models.Booking.booked_room_id==request.booked_room_id,
    models.Booking.check_in_date==request.check_in_date).first()

    if existing_booking:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT,detail=f"Booking already exists for {current_user.username}")

    room = db.query(models.Room).filter(models.Room.id==request.booked_room_id).first()

    if not room:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,detail=f"room with id {request.booked_room_id} not found")

    #overlapping booking 

    overlapping_booking = db.query(models.Booking).filter(
        models.Booking.booked_room_id==request.booked_room_id,
        request.check_in_date<models.Booking.check_out_date,
        request.check_out_date>models.Booking.check_in_date
    ).first()

    if overlapping_booking:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT,detail="room has been already booked for this date slot")
    
    nights = (request.check_out_date-request.check_in_date).days

    if nights<=0:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,detail="check-out date must be greater tha check-in date ")
    total_price = nights * room.price_per_night 

    new_booking = models.Booking(guest_id=current_user.id,booked_room_id=request.booked_room_id,
    check_in_date=request.check_in_date,check_out_date=request.check_out_date,hotel_id=room.hotel_id,
    total_price=total_price)
    
    db.add(new_booking)
    db.commit()
    db.refresh(new_booking)

    if hasattr(current_user,'phoneNumber') and current_user.phoneNumber:
        send_sms.delay(to_number = current_user.phoneNumber, 
        message= f"""Appointment for {room.title} done by {current_user.username} from {request.check_in_date}
        to {request.check_out_date}""")
    else:
        print("No phone number found for user. SMS not sent")       

    return new_booking

@router.get("/bookings/me",status_code=200,response_model=List[schemas.ShowBooking])
def viewbookings(db:Session=Depends(get_db),current_user:schemas.ShowUser=Depends(oauth2.get_current_user)):
    if current_user.role !='guest':
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,detail='unauthorised access')

    cache_key = f"all_booking_{current_user.id}"
    cache_booking = redis_client.get(cache_key)
    if cache_booking:
        print("Serving booking from redis cache")
        return json.loads(cache_booking)

    bookings = db.query(models.Booking).filter(models.Booking.guest_id==current_user.id).all()

    if not bookings:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,detail=f"no bookings found for {current_user.username}")

    booking_redis = [schemas.ShowBooking.from_orm(booking).model_dump() for booking in bookings]
    redis_client.setex(cache_key,60,json.dumps(jsonable_encoder(booking_redis)))
    
    return booking_redis

@router.get("/allbookings",status_code=200,response_model=List[schemas.ShowBooking])
def allbookings(db:Session=Depends(get_db),current_user:schemas.ShowUser=Depends(oauth2.get_current_user)):
    if current_user.role !='admin':
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,detail="unauthorised access")

    cache_booking = redis_client.get("all_booking")
    if cache_booking:
        print("serving booking from cache redis")
        return json.loads(cache_booking)

    all_booking =  db.query(models.Booking).all()

    if not all_booking:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,detail=f"no bookings found")

    booking_redis = [schemas.ShowBooking.from_orm(booking).model_dump() for booking in all_booking]
    redis_client.setex("all_booking",60,json.dumps(jsonable_encoder(booking_redis)))
    
    return booking_redis

@router.get("/bookings/hotel/{id}",status_code=200,response_model=List[schemas.ShowBooking])
def bookinghotel(id:int,db:Session=Depends(get_db),current_user:schemas.User=Depends(oauth2.get_current_user)):
    if current_user.role not in ['admin','owner']:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,detail="unauthorised access")

    hotel = db.query(models.Hotel).filter(models.Hotel.id==id).first()

    if not hotel:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,detail=f"hotel with id {id} not found")
    
    if current_user.role=="owner" and current_user.id!= hotel.owner_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,detail="you can only view bookings of your own hotel")

    cache_key=f"hotel_{id}"
    cache_booking = redis_client.get(cache_key)

    if cache_booking:
        print("serving booking from cache redis")
        return json.loads(cache_booking)

    hotel_booking = db.query(models.Booking).filter(models.Booking.hotel_id==id).all()

    if not hotel_booking:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,detail="no bookings found for this hotel")

    #hotel = db.query(models.Hotel).filter(models.Hotel.id==hotel_booking.hotel_id).first()

    
    hotel_redis = [schemas.ShowBooking.from_orm(booking).model_dump() for booking in hotel_booking]
    redis_client.setex(cache_key,60,json.dumps(jsonable_encoder(hotel_redis)))

    return hotel_redis

@router.patch("/bookings/{id}/approve",status_code=status.HTTP_202_ACCEPTED)
def approvebooking(id:int,db:Session=Depends(get_db),current_user:schemas.User=Depends(oauth2.get_current_user)):

    if current_user.role not in ['owner','admin']:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,detail="unauthorised access")

    approved_booking = db.query(models.Booking).filter(models.Booking.id==id,models.Booking.status=='approved').first()

    if approved_booking:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT,detail="booking has alreay been approved")

    rejected_booking = db.query(models.Booking).filter(models.Booking.id==id,models.Booking.status=="rejected").first()

    if rejected_booking:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT,detail="booking has already been rejected")
    
    booking = db.query(models.Booking).filter(models.Booking.id==id,models.Booking.status=='pending').first()

    if not booking:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,detail=f"booking with id {id} not found")
    
    room = db.query(models.Room).filter(models.Room.id==booking.booked_room_id).first()

    if not room :
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,detail="room not found")
    
    hotel  = db.query(models.Hotel).filter(models.Hotel.id==room.hotel_id).first()

    if not hotel:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,detail="hotel not found")
    
    if current_user.role=="owner" and current_user.id!=hotel.owner_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,detail="you can only approve your own hotel bookings")


    user = db.query(models.User).filter(models.User.id==booking.guest_id).first()

    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,detail="user not found")

    booking.status='approved'
    room.availability_status="booked"
    db.commit()

    if hasattr(user,'phoneNumber') and user.phoneNumber:
        send_sms.delay(to_number=user.phoneNumber,
        message=f"Your booking for {room.title}  of {hotel.name} for {booking.check_in_date} has been approved")
    else:
        print("No phone number found for user. SMS not sent")  

    return {"Message":"Booking Request has been Approved"}

@router.patch("/bookings/{id}/reject",status_code=status.HTTP_202_ACCEPTED)
def rejectbookings(id:int,db:Session=Depends(get_db),current_user:schemas.User=Depends(oauth2.get_current_user)):

    if current_user.role not in ['owner', 'admin']:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,detail="unauthorised access")

    approved_booking = db.query(models.Booking).filter(models.Booking.id==id,models.Booking.status=='approved').first()

    if approved_booking:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT,detail="booking has already been approved")

    rejected_booking = db.query(models.Booking).filter(models.Booking.id==id,models.Booking.status=="rejected").first()

    if rejected_booking:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT,detail="booking has alreay been rejected")

    booking = db.query(models.Booking).filter(models.Booking.id==id,models.Booking.status=='pending').first()

    if not booking:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,detail="booking not found")

    user = db.query(models.User).filter(models.User.id==booking.guest_id).first()

    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,detail='user not found')

    room = db.query(models.Room).filter(models.Room.id==booking.booked_room_id).first()

    if not room:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,detail="room not found")

    hotel = db.query(models.Hotel).filter(models.Hotel.id==room.hotel_id).first()

    if not hotel:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,detail="hotel not found")
    
    if current_user.role=="owner" and current_user.id!=hotel.owner_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,detail="you can only reject your own hotel bookings")


    booking.status='rejected'
    room.availability_status="available"
    db.commit()

    if hasattr(user,'phoneNumber') and user.phoneNumber:
        send_sms.delay(to_number=user.phoneNumber,
        message=f"Your booking for {room.title} of {hotel.name} for {booking.check_in_date} has been rejected")   
    else:
        print("No phone number found for user. SMS not sent")    

    return {"Message":"Booking Request has been Rejected"}

@router.delete("/deletebookings/{id}",status_code=200)
def deletebookings(id:int,db:Session=Depends(get_db),current_user:schemas.User=Depends(oauth2.get_current_user)):

    if current_user.role !='guest':
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,detail="unauthorised access")

    booking = db.query(models.Booking).filter(models.Booking.id==id,models.Booking.status=='pending').first()

    if not booking:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,detail="booking not found")

    if booking.guest_id!=current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,detail="you can only delete your own booking")

    room = db.query(models.Room).filter(models.Room.id==booking.booked_room_id).first()

    if not room :
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,detail="room not found")

    hotel = db.query(models.Hotel).filter(models.Hotel.id==room.hotel_id).first()

    if not hotel:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,detail="Hotel not found")

    room_title = room.title
    hotel_name = hotel.name

    db.delete(booking)
    db.commit()

    if hasattr(current_user,'phoneNumber') and current_user.phoneNumber:
        send_sms.delay(to_number=current_user.phoneNumber,
        message=f"Your booking for {room.title} of {hotel.name}  for {booking.check_in_date}  has been cancelled")
    else:
        print("No phone number found for user. SMS not sent")       

    return {"Message":"Booking cancelled"}
      