from sqlalchemy import Column, Integer, String,ForeignKey, DateTime,Date,Time,Boolean,Text,Float
from hotel_booking_stripe.database import Base
from sqlalchemy.orm import relationship
from datetime import datetime 
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy import Column, String


class User(Base):
    __tablename__ ="users"

    id = Column(Integer,primary_key=True,index=True)
    username = Column(String,nullable=False)
    email = Column(String,nullable=False)
    password = Column(String,nullable=False)
    phoneNumber = Column(String)
    role = Column(String,default='guest')
    created_at = Column(DateTime,default=datetime.utcnow())

    hotel = relationship("Hotel",back_populates='owner')
    booking = relationship("Booking",back_populates='guest')
    favourites = relationship("Favourites",back_populates="user")
    message  = relationship("Messages",back_populates="user")
    reviews = relationship('Review',back_populates='guest')

class Hotel(Base):
    __tablename__ = "hotel"

    id = Column(Integer,primary_key=True,index=True)
    owner_id = Column(Integer,ForeignKey('users.id'),nullable=False)
    name = Column(String,nullable=False)
    description = Column(String)
    address = Column(String)
    city = Column(String)
    country = Column(String)
    amenities = Column(String)
    created_at = Column(DateTime,default=datetime.utcnow())

    owner = relationship("User",back_populates='hotel')
    rooms = relationship('Room',back_populates='hotel')
    hotel_image = relationship('HotelImage',back_populates='hotel')
    booking = relationship('Booking',back_populates='hotel')
    messages = relationship("Messages",back_populates="hotel")
    reviews = relationship('Review',back_populates='hotel')

class Room(Base):
    __tablename__ = 'rooms'

    id = Column(Integer,primary_key=True,index=True)
    hotel_id = Column(ForeignKey('hotel.id'),nullable=False)
    title = Column(String,nullable=False)
    description = Column(String)
    price_per_night = Column(Integer,nullable=False)
    max_guests = Column(Integer,nullable=False)
    bed_type = Column(String,default='single')
    room_type = Column(String,default='standard')
    availability_status = Column(String,default='available')
    created_at = Column(DateTime,default=datetime.utcnow())

    hotel = relationship("Hotel",back_populates='rooms')
    booking = relationship("Booking",back_populates='booked_room')
    room_image = relationship('RoomImage',back_populates='room')
    favourites = relationship("Favourites",back_populates="room")
    message = relationship("Messages",back_populates="room")
    

class Booking(Base):
    __tablename__="booking"

    id = Column(Integer,primary_key=True,index=True)
    guest_id = Column(Integer,ForeignKey('users.id'),nullable=False)
    booked_room_id = Column(Integer,ForeignKey('rooms.id'),nullable=False)
    hotel_id = Column(Integer,ForeignKey('hotel.id'),nullable=False)
    check_in_date = Column(Date)
    check_out_date = Column(Date)
    total_price = Column(Integer)
    status = Column(String,default='pending')
    created_at = Column(DateTime,default=datetime.utcnow())
    is_paid = Column(Boolean, default=False)

    guest = relationship("User",back_populates='booking')
    booked_room = relationship("Room",back_populates='booking')
    hotel = relationship('Hotel',back_populates='booking')


class RoomImage(Base):
    __tablename__ = "roomimage"

    id = Column(Integer,primary_key=True,index=True,autoincrement=True,nullable=False)
    user_id = Column(Integer,ForeignKey('users.id'),nullable=False)
    room_id = Column(Integer,ForeignKey('rooms.id'),nullable=False)
    image_url = Column(String)
    uploaded_at = Column(DateTime,default=datetime.utcnow())

    room  = relationship('Room',back_populates='room_image')
    uploader = relationship('User')
   

class HotelImage(Base):
    __tablename__ = "hotelimage"
    id = Column(Integer,primary_key=True,index=True,nullable=False)
    user_id = Column(Integer,ForeignKey('users.id'),nullable=False)
    hotel_id = Column(Integer,ForeignKey('hotel.id'),nullable=False)
    image_url  = Column(String)
    uploaded_at = Column(DateTime,default=datetime.utcnow())

    hotel = relationship("Hotel",back_populates='hotel_image')
    uploader = relationship('User')

class Favourites(Base):
    __tablename__ = "favourites"

    id = Column(Integer,primary_key=True,index=True)
    guest_id = Column(Integer,ForeignKey('users.id'),nullable=False)
    room_id = Column(Integer,ForeignKey('rooms.id'),nullable=False)

    created_at = Column(DateTime,default=datetime.utcnow())

    room = relationship("Room",back_populates="favourites")
    user = relationship('User',back_populates="favourites")

class Messages(Base):

    __tablename__="messages"

    id  = Column(Integer,primary_key=True,index=True)
    sender_id = Column(Integer,ForeignKey('users.id'),nullable=False)
    hotel_id = Column(Integer,ForeignKey('hotel.id'),nullable=False)
    room_id = Column(Integer,ForeignKey('rooms.id'),nullable=False)
    message = Column(String)
    created_at = Column(DateTime,default=datetime.utcnow())

    user = relationship('User',back_populates='message')
    hotel = relationship('Hotel',back_populates='messages')
    room = relationship('Room',back_populates="message")


class Review(Base):
    __tablename__ = "review"

    id = Column(Integer,primary_key=True,nullable=False)
    guest_id = Column(Integer,ForeignKey('users.id'),nullable=False)
    hotel_id = Column(Integer,ForeignKey('hotel.id'),nullable=False)
    rating = Column(Float)
    comment = Column(Text)
    sentiment = Column(String)
    confidence = Column(Float)

    guest = relationship('User',back_populates='reviews')
    hotel = relationship('Hotel',back_populates='reviews')

  