from pydantic import BaseModel
from typing import List,Optional
from datetime import datetime,date,time
from pydantic import BaseModel, EmailStr,ConfigDict

class User(BaseModel):
    username:str 
    email:str 
    password:str 
    phoneNumber:str 
    role:str 

class UpdateUser(BaseModel):
    username:str
    email:str
    phoneNumber:str

class ResUser(BaseModel):
    username:str 
    email:str 
    phoneNumber:str 
    role:str 

    class Config():
        from_attributes = True

class ReviewUser(BaseModel):
    username:str 
    email:str 
    phoneNumber:str 
   

    class Config():
        from_attributes = True

class ShowUser(BaseModel):
    username:str 
    email:str 
   # password:str
    phoneNumber:str 
    role:str 

    class Config():
        from_attributes = True

class Hotel(BaseModel):
    
    name:str 
    description:str 
    address:str 
    city:str 
    country:str 
    amenities:str 

class ResHotel(Hotel):
    owner:ShowUser

    class Config():
        from_attributes = True

class ReviewHotel(BaseModel):
    name:str 
    description:str 
    address:str 
    city:str 
    country:str 

    class Config():
        from_attributes = True
    
    

class Room(BaseModel):
    #hotel_id:int 
    title:str 
    description:str 
    price_per_night:int 
    max_guests:int 
    bed_type:str 
    room_type:str 
    availability_status:str

class UpdateRoom(BaseModel):
    title:Optional[str]=None 
    description:Optional[str]=None  
    price_per_night:Optional[int]=None
    max_guests:Optional[int]=None
    bed_type:Optional[str]=None  
    room_type:Optional[str]=None  
    availability_status:Optional[str]=None 

class ResRoom(Room):
    class Config():
        from_attributes = True

class ShowRoom(BaseModel):
    #hotel_id:int 
    title:str 
    description:str 
    price_per_night:int 
    max_guests:int 
    bed_type:str 
    room_type:str 
    availability_status:str
    hotel:ResHotel
   # booking:ShowBooking

    class Config():
        from_attributes = True



class Booking(BaseModel):
    #guest_id:int 
    booked_room_id:int 
    check_in_date:date
    check_out_date:date
    #status:str


class Favourites(BaseModel):
    room_id:int 

class ShowFavourites(Favourites):
    room:ShowRoom
    user:ShowUser

    class Config():
        from_attributes = True

class Messages(BaseModel):
    #hotel_id:int
    room_id:int
    message:str

class ShowBooking(BaseModel):
    #guest_id:int
    #booked_room_id:int 
    check_in_date:date
    check_out_date:date
    total_price:int 
    status:str
    guest:ShowUser
    booked_room:ShowRoom

    class Config():
        from_attributes = True


class RoomDetails(BaseModel):
    hotel_id:int 
    title:str 
    description:str 
    price_per_night:int 
    max_guests:int 
    bed_type:str 
    room_type:str 
    availability_status:str
    hotel:ResHotel
    booking:List[ShowBooking]

    class Config():
        from_attributes=True

    
class HotelImage(BaseModel):
        image_url :str
        uploader:ShowUser 
        hotel:ResHotel
        
        class Config():
            from_attributes = True
    
class ShowHotelImage(BaseModel):
    image_url :str
    uploader:ShowUser 
    class Config():
        from_attributes = True

class ReviewHotel(BaseModel):
    name:str 
    description:str 
    address:str 
    city:str 
    country:str 
    hotel_image:List[ShowHotelImage]

    class Config():
        from_attributes = True
    


class ShowHotel(Hotel):
    owner:ShowUser
    #booking:List[ShowBooking]
    rooms:List[ResRoom]
    hotel_image:List[ShowHotelImage]

    class Config():
        from_attributes=True

class ShowMessages(BaseModel):
    message:str
    user:ShowUser
    #hotel: ResHotel
    room :ShowRoom

    class Config():
        from_attributes = True

    #hotel_image:ShowImage

class RoomImage(BaseModel):
    image_url:str
    room:ShowRoom
    uploader:ShowUser 
    class Config():
        from_attributes = True

class ShowRoomImage(RoomImage):
    class Config():
        from_attributes = True

class ChatHotel(Hotel):
    #owner:Optional[ShowUser]=None
    #rooms:Optional[ShowRoom]=None
    #@hotel_image:Optional[ShowHotelImage] = None

    class Config():
        from_attributes = True

class RoomsOut(BaseModel):
   # hotel_id:int 
    title:str 
    description:str 
    price_per_night:int 
    max_guests:int 
    bed_type:str 
    room_type:str 
    availability_status:str
    hotel:ChatHotel
   # room_image:List[RoomImage]= []

    class Config():
        from_attributes = True


class ResRoom(BaseModel):
    title:str
    description:str 
    price_per_night:str 
    max_guests:int 
    bed_type:str 
    room_type:str 
    availability_status:str 

    hotel:ShowHotel
    favourites : ShowFavourites

    class Config():
        from_attributes=True


class ShowUser(BaseModel):
    username:str 
    email:str 
    phoneNumber:str 
    role:str 

    hotel:List[ResHotel]
    booking:List[ShowBooking]
    favourites:List[ShowFavourites]
    message:List[ShowMessages]

    class Config():
        from_attributes = True


class Token(BaseModel):
    access_token:str 
    token_type:str

class tokendata(BaseModel):
    email:str

class RequestResetPassword(BaseModel):
    email:str

class ResetPassword(BaseModel):
    new_password:str

class Chatbot(BaseModel):
    message:str

class UserRole(BaseModel):
    role:str

class ReviewCreate(BaseModel):
    rating:float
    comment:str

class ReviewOut(BaseModel):
    id:int
    rating:float
    comment:str 
    sentiment:str 
    confidence:float

    guest:ReviewUser
    hotel:ReviewHotel

    class Config():
        from_attributes = True

class HotelQA(BaseModel):
    question:str 
    city:Optional[str] = None


