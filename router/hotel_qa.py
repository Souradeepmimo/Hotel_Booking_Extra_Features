from fastapi import APIRouter, Depends, HTTPException,status
from sqlalchemy.orm import Session
from transformers import pipeline
from hotel_booking_stripe import database, schemas, models
from hotel_booking_stripe.router import oauth2
from typing import Optional


router = APIRouter(tags=['HotelQA'])

get_db = database.get_db

qa_pipeline = pipeline("question-answering", model="deepset/roberta-base-squad2")


@router.post("/Hotelfaq")
def Hotelfaq(request:schemas.HotelQA,db:Session=Depends(get_db)):
    
   
    hotels = db.query(models.Hotel).all()
    if not hotels:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,detail="no hotel found")

    question_lower = request.question.lower()
    hotel_found = None 
    for hotel in hotels:
        if hotel.name.lower() in question_lower:
            hotel_found = hotel 
            break

    if not hotel_found:

       return{
            "question":request.question,
            "answer":"Could not find the hotel you mentioned in our database"
       }

    rooms = db.query(models.Room).filter(models.Room.hotel_id==hotel_found.id).all()
    reviews = db.query(models.Review).filter(models.Review.hotel_id==hotel_found.id).limit(5).all()

    if "capacity" in question_lower or "guests" in question_lower:
        for room in rooms:
            if room.room_type.lower() in question_lower:
                return{
                        "question":request.question,
                         "answer":f"{room.room_type} room can accomodate {room.max_guests} guests from db"
                    }
            
        #return {
        #    "question": request.question,
        #    "answer": f"No matching room type found at {hotel_found.name} in our database"
        #}
                    
    if "amenities" in question_lower or any(a in question_lower for a in ["wifi", "pool", "gym", "fitness center"]):
        return {
                "question":request.question,
                "answer":f"Yes {hotel_found.name} has {hotel_found.amenities} facilities from db"}

    if any(word in question_lower for word in ["location", "city", "address"]):
        return{
                "question":request.question,
                "answer":f"{hotel_found.name} is located at {hotel_found.address} at {hotel_found.city} in {hotel_found.country} from db"
            }

    context = ""
    
    context += f""" {hotel_found.name} is at {hotel_found.address},{hotel_found.city},{hotel_found.country}"""
    context += f"\n It offers Amenities such as:{hotel_found.amenities}" 
   
    for room in rooms:
        context +=f"{room.room_type}room, capacity:{room.max_guests}"  
    for review in reviews:
        context += f"/n Guest says: {review.comment}"
    
    if not context.strip():
        return {
            "question":request.question,
            "answer":"No information available in the database"
        }
    print(context)
    try:
    
        answer = qa_pipeline(question=request.question,context=context)
       
        return {
            "question":request.question,
            "answer":answer['answer'],
            "score":round(answer['score'],3)
        }
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        detail=f"failed to process question:{e}")


