import os
import asyncio
from typing import Optional
from fastapi import FastAPI, HTTPException, Security, Depends
from fastapi.security import APIKeyHeader
from tweety import TwitterAsync

# Define the expected header key. auto_error=False allows us to handle the missing header
# manually when the API key is actually required.
api_key_header = APIKeyHeader(name="TW_LENS_API_KEY", auto_error=False)


async def verify_api_key(api_key: Optional[str] = Security(api_key_header)):
    expected_api_key = os.environ.get("TW_LENS_API_KEY")

    # If no API key is configured, security is disabled.
    if not expected_api_key:
        return None

    # If configured but header is missing or incorrect
    if not api_key or api_key != expected_api_key:
        raise HTTPException(status_code=403, detail="Invalid or missing TW_LENS_API_KEY header")
    return api_key


# Apply the security dependency globally
app = FastAPI(title="tw-lens API", dependencies=[Depends(verify_api_key)])

tw_app = None
DELAY_BETWEEN_RETRIES = 2  # seconds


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


async def fetch_and_format_tweets(fetch_coroutine, count: int):
    max_retries = 3
    for attempt in range(max_retries):
        try:
            items = await fetch_coroutine
            results = []

            for item in items:
                if len(results) >= count:
                    break

                sub_items = getattr(item, "tweets", [item]) if hasattr(item, "tweets") else [item]

                for sub_item in sub_items:
                    if len(results) >= count:
                        break

                    item_id = getattr(sub_item, "id", None)
                    if not item_id:
                        continue

                    author = getattr(sub_item.author, "username", "unknown") if hasattr(sub_item, "author") else "unknown"
                    text = getattr(sub_item, "text", str(sub_item))
                    created_on = str(getattr(sub_item, "created_on", ""))

                    results.append(
                        {
                            "id": str(item_id),
                            "author": author,
                            "text": text,
                            "created_at": created_on,
                            "url": f"https://x.com/{author}/status/{item_id}" if author != "unknown" else "",
                        }
                    )

            if len(results) > 0:
                return {"status": "success", "count": len(results), "data": results}

            await asyncio.sleep(0.5)

        except Exception as e:
            if attempt == max_retries - 1:
                global tw_app
                tw_app = None
                raise HTTPException(status_code=500, detail=f"Failed after {max_retries} attempts. Error: {str(e)}")
            await asyncio.sleep(DELAY_BETWEEN_RETRIES)

    return {"status": "success", "count": 0, "data": []}


@app.get("/timeline/{count}")
async def get_timeline(count: int):
    client = await get_twitter_client()
    return await fetch_and_format_tweets(client.get_home_timeline(), count)


@app.get("/notifications/{count}")
async def get_tweet_notifications(count: int):
    client = await get_twitter_client()
    # Uses the documented method to get tweets from users with the bell enabled
    return await fetch_and_format_tweets(client.get_tweet_notifications(), count)


@app.get("/lists/{list_id}/{count}")
async def get_list_tweets(list_id: str, count: int):
    client = await get_twitter_client()
    # Fetches the feed for a specific list
    return await fetch_and_format_tweets(client.get_list_tweets(list_id), count)


@app.get("/lists")
async def get_my_lists():
    """Fetches the authenticated user's lists to retrieve list IDs."""
    client = await get_twitter_client()
    max_retries = 3

    for attempt in range(max_retries):
        try:
            # Uses the documented get_lists method
            lists = await client.get_lists()
            results = []

            for lst in lists:
                results.append(
                    {
                        "id": getattr(lst, "id", None),
                        "name": getattr(lst, "name", "unknown"),
                        "description": getattr(lst, "description", ""),
                        "member_count": getattr(lst, "member_count", 0),
                    }
                )

            if len(results) > 0:
                return {"status": "success", "count": len(results), "data": results}

            await asyncio.sleep(0.5)

        except Exception as e:
            if attempt == max_retries - 1:
                global tw_app
                tw_app = None
                raise HTTPException(status_code=500, detail=f"Failed fetching lists. Error: {str(e)}")
            await asyncio.sleep(DELAY_BETWEEN_RETRIES)

    return {"status": "success", "count": 0, "data": []}
