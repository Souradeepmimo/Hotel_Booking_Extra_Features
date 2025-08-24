from fastapi import APIRouter,Depends,status,Response,HTTPException
from pydantic import BaseModel
from transformers import pipeline
from hotel_booking_stripe import database,schemas,models
from sqlalchemy.orm import Session
from hotel_booking_stripe.router import oauth2 

classifier = pipeline("zero-shot-classification",model="facebook/bart-large-mnli")

router = APIRouter(tags=["FakeReview"])

get_db = database.get_db

@router.get("/detectfakereview/{id}")
def FakeReview(id:int,db:Session=Depends(get_db),current_user:schemas.User=Depends(oauth2.get_current_user)):
    if current_user.role!="admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,detail="only admin has access")

    review = db.query(models.Review).filter(models.Review.id==id).first()

    if not review:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,detail="review not found")

    labels = ["genuine customer review", "promotional or exaggerated fake review"]
    result = classifier(review.comment,candidate_labels=labels)

    prediction =  result['labels'][0]
    confidence = result['scores'][0]

    return {
        "Review":review.comment,
        "Prediction":prediction,
        "Confidence":round(float(confidence),3)
    }
