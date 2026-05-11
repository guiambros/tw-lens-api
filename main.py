import os
import asyncio
from fastapi import FastAPI, HTTPException
from tweety import TwitterAsync

app = FastAPI(title="X Timeline API")

# Global variable to maintain a "warm" session across requests
tw_app = None

async def get_twitter_client():
    """Lazily initialize and cache the authenticated client."""
    global tw_app
    if tw_app is None:
        auth_token = os.environ.get("AUTH_TOKEN")
        ct0 = os.environ.get("CT0")
        
        if not auth_token or not ct0:
            raise HTTPException(status_code=500, detail="Missing AUTH_TOKEN or CT0 environment variables")
            
        tw_app = TwitterAsync("api_session")
        await tw_app.load_cookies({"auth_token": auth_token, "ct0": ct0})
    return tw_app

@app.get("/timeline/{count}")
async def get_timeline(count: int):
    client = await get_twitter_client()
    
    max_retries = 3
    for attempt in range(max_retries):
        try:
            tweets = await client.get_home_timeline()
            results = []
            
            for i, tweet in enumerate(tweets):
                if i >= count:
                    break
                results.append({
                    "id": tweet.id,
                    "author": tweet.author.username,
                    "text": tweet.text,
                    "created_at": str(tweet.created_on),
                    "url": f"https://x.com/{tweet.author.username}/status/{tweet.id}"
                })
                
            # If data is successfully retrieved, break the retry loop
            if len(results) > 0:
                return {"status": "success", "count": len(results), "data": results}
                
            # If 0 tweets returned, it is likely a cursor/cold-start drop. 
            # Pause briefly and let the loop try again.
            await asyncio.sleep(0.5)
            
        except Exception as e:
            # If the library throws a hard exception, catch it and retry
            if attempt == max_retries - 1:
                # Clear the broken session on final failure so the next request tries fresh
                global tw_app
                tw_app = None
                raise HTTPException(status_code=500, detail=f"Failed after {max_retries} attempts. Last error: {str(e)}")
            await asyncio.sleep(1)
            
    # If all retries complete without error but still yield 0 tweets
    return {"status": "success", "count": 0, "data": []}
