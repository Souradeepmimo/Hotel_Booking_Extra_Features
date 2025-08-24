import os
import re
import ast
import httpx
from dotenv import load_dotenv
from fastapi import APIRouter, HTTPException
from hotel_booking_stripe import schemas 

load_dotenv()
GROQ_API_KEY = os.getenv("GROQ_API_KEY")

router = APIRouter(tags=['Chatbot'])

@router.post("/Chatbot")
async def chatbot(request:schemas.Chatbot):
    try:
        prompt = f"""
        You are a helpful hotel booking assistant.

        Tasks:
        1. Understand the user's message about booking a room.
        2. Respond briefly in a warm, human-like tone, acknowledging the request.
        3. Extract a Python dictionary with the following keys:
        - 'city' (exact name of the city if mentioned, otherwise empty string)
        - 'country' (exact name of the country if mentioned, otherwise empty string)
        - 'room_type' (match to the closest standard type in DB: e.g., 'standard', 'deluxe', 'presidential', 'suite', 'single', 'double'. Ignore adjectives like 'large', 'small', 'spacious')
        - 'bed_type' (e.g., 'single', 'double')
        - 'price_per_night' (maximum price as an integer, null if not specified)

        Rules:
        - Only include keys explicitly mentioned by the user; do NOT invent values.
        - Normalize 'room_type' by stripping adjectives (e.g., 'Large Presidential Room' → 'Presidential').
        - 'city' and 'country' must exactly match what the user wrote (no guessing).
        - 'price_per_night' must be an integer; use null if not mentioned.
        - Put the dictionary on a NEW LINE and it must be the LAST PART of your response.
        - Do not return text inside the dictionary, only the Python dictionary.

        Example:
        Input: "I want a large deluxe room in Mumbai under 5000"
        Output:
        Got it! Looking for a deluxe room in Mumbai under 5000. Let me find some great options for you!
        {{'city': 'Mumbai', 'country': '', 'room_type': 'Deluxe', 'bed_type': '', 'price_per_night': 5000}}
        User: {request.message}"""

        # Step 1: Call Groq API
        async with httpx.AsyncClient() as client:
            groq_response = await client.post(
                "https://api.groq.com/openai/v1/chat/completions",
                headers={
                    "Authorization": f"Bearer {GROQ_API_KEY}",
                    "Content-Type": "application/json"
                },
                json={
                    "model": "llama3-70b-8192",
                    "messages": [
                        {"role": "system", "content": "You extract structured filters from user property queries."},
                        {"role": "user", "content": prompt}
                    ]
                }
            )
        
        if groq_response.status_code != 200:
            raise HTTPException(status_code=groq_response.status_code,detail=f"Error from Groq API: {groq_response.text}")

        bot_reply = groq_response.json()["choices"][0]["message"]["content"].strip()
        print("BOT RAW REPLY:\n", bot_reply)

        match = re.search(r"\{.*?\}",bot_reply,re.DOTALL)
        if not match:
            raise HTTPException(status_code=500,detail="Could not extract dictionary from bot reply")
        
        dict_string = match.group(0)
        assistant_message = bot_reply[:match.start()].strip()

        try:
            filters = ast.literal_eval(dict_string)
        except Exception:
            try:
                filters = json.loads(dict_string.replace("'",'"'))
            except Exception as e:
                raise HTTPException(status_code=500,detail=f"Failed to parse dictionary:{str(e)}")

        async with httpx.AsyncClient() as client2:
            room_response = await client2.post("http://localhost:8000/filterrooms",json=filters)

        if room_response.status_code !=200:
            return {
                "assistant_message":  "Oops! I couldn't find any matching rooms. Can I suggest something else?",
                "filters_used": filters,
                "matched_rooms": []
            }
        
        matched_rooms = room_response.json()

        return {
            "assistant_message":assistant_message,
            "filters_used":filters,
            "matched_rooms":matched_rooms
        }

    except Exception as e:
        raise HTTPException(status_code=500,detail=f"Internal error:{str(e)}")
        
            