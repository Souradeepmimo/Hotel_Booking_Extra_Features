from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.orm import Session
from transformers import pipeline
from hotel_booking_stripe import database, models,schemas
from hotel_booking_stripe.router import oauth2

router = APIRouter(tags=['Review'])

get_db = database.get_db

sentiment_analyzer = pipeline("sentiment-analysis")

@router.post("/createreview/{hotel_id}",status_code=status.HTTP_201_CREATED,response_model=schemas.ReviewOut)
def createreview(request:schemas.ReviewCreate,hotel_id:int,db:Session=Depends(get_db), current_user:schemas.User=Depends(oauth2.get_current_user)):
    if current_user.role!='guest':
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,detail="only guest can post reviews")
    
    hotel = db.query(models.Hotel).filter(models.Hotel.id==hotel_id).first()

    if not hotel:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,detail=f"hotel with id {hotel_id} not found")

    try:
        result = sentiment_analyzer(request.comment)[0]
        sentiment = result['label']
        confidence = round(result['score'],3)

        new_review = models.Review(guest_id=current_user.id,hotel_id=hotel_id,rating=request.rating,
        comment=request.comment,sentiment=sentiment,confidence=confidence)

        db.add(new_review)
        db.commit()
        db.refresh(new_review)

        return new_review

    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,detail=f"error creating the review ")

       
   

      

