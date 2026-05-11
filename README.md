# tw-lens API

A lightweight, containerized REST API that acts as a bridge to X's internal GraphQL endpoints. It extracts chronological feeds (timelines, notifications, and lists) and serves them as clean, client-ready JSON without requiring official API developer access.

Built with FastAPI and [tweety](https://github.com/mahrtayyab/tweety).

## Features

* **Multi-Feed Extraction:** Supports Home Timelines, Notifications, and specific Twitter Lists.
* **Session Persistence:** Maintains "warm" async client sessions to mitigate X's cold-start data drops.
* **Stateless Container:** Authentication tokens are passed as environment variables, keeping the image disposable and secure.
* **User-friendly:** Includes a unified `lens.sh` script with hot-reload capabilities for rapid iteration.

---

## Prerequisites

To bypass X's guest limits, the API requires the session cookies of a standard logged-in account. You must extract these manually from a browser:

1. Log into [x.com](https://x.com) on a desktop browser.
2. Open Developer Tools (F12) -> Application (Chrome) or Storage (Firefox) -> Cookies.
3. Locate and copy the values for:
   * `auth_token`
   * `ct0`

---

## Quick Start

The deployment is managed via the included `lens.sh` bash script.

### 1. Configure Tokens
Open `lens.sh` and replace the placeholder variables at the top of the file, or export them in the terminal environment:

```bash
AUTH_TOKEN="your_auth_token_here"
CT0="your_ct0_here"

# Optional: Add an API key to secure your instance
TW_LENS_API_KEY="your_api_key_here"
```

### 2. Build the Image
The build script automatically forces a cache invalidation to pull the absolute latest commits from the `tweety-ns` repository, ensuring the parsers match X's current DOM structure.

```bash
./lens.sh --build
```

### 3. Run the Container
Spin up the service. By default, it binds to port 8000.

```bash
./lens.sh --run
```
*(Optional: Use `--port 8080` to bind to a different external port).*

### Alternative: Building and Running Docker manually
If you prefer to build and run the docker container manually, you can use:

**Build:**
```bash
docker build --build-arg CACHEBUST=$(date +%s) -t tw-lens .
```

**Run:**
```bash
docker run -d \
  --name tw-lens \
  -p 8000:8000 \
  -e AUTH_TOKEN="your_auth_token_here" \
  -e CT0="your_ct0_here" \
  -e TW_LENS_API_KEY="your_api_key_here" \
  tw-lens
```

---

## API Reference

All endpoints return a standardized JSON structure:

```json
{
  "status": "success",
  "count": 10,
  "data": [
    {
      "id": "1800000000000000000",
      "author": "username",
      "text": "Tweet content here...",
      "created_at": "2024-05-11 12:00:00+00:00",
      "url": "https://x.com/username/status/1800000000000000000"
    }
  ]
}
```

### Endpoints

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/timeline/{count}` | Retrieves `count` number of tweets from the authenticated account's chronological "Following" timeline. |
| `GET` | `/notifications/{count}` | Retrieves `count` number of notifications (mentions, replies, or interactions). |
| `GET` | `/lists` | Returns metadata and IDs for all lists owned or followed by the account. |
| `GET` | `/lists/{list_id}/{count}` | Retrieves `count` number of tweets from the specified list. |

---

## Usage Examples

Once the service is running, you can consume the API using `curl`. 

**Note:** If you configured a `TW_LENS_API_KEY` when running docker, you must provide it in every request using the `TW_LENS_API_KEY` header. If no key was configured, security is disabled and the header is not required.

**Fetch Home Timeline (20 tweets):**
```bash
# without API Key (default)
curl -X GET http://localhost:8000/timeline/20

# with API Key (same for all commands below; ommited for brevity)
curl -H "TW_LENS_API_KEY: your_api_key_here" -X GET http://localhost:8000/timeline/20
```

**Fetch Notifications (10 items):**
```bash
curl -X GET http://localhost:8000/notifications/10
```

**List all your Twitter Lists:**
```bash
curl -X GET http://localhost:8000/lists
```

**Fetch Tweets from a specific List (ID: `123456789`, 15 tweets):**
```bash
curl -X GET http://localhost:8000/lists/123456789/15
```

---

## Development

To work on the `main.py` logic without rebuilding the container or using interactive shells, use the debug flag. This mounts the local `main.py` file directly into the container and enables Uvicorn's hot-reload feature.

```bash
./lens.sh --run-debug
```
*Note: Any changes saved to `main.py` on the host machine will immediately trigger a server restart inside the container.*

---

## Architecture Notes & Stability

* **Rate Limiting:** This API mimics a human browsing session. Aggressive polling (e.g., fetching a timeline every 5 seconds) will likely result in the `auth_token` being rate-limited or the account being banned. It is recommended to poll no faster than once every 5 to 15 minutes. You've been warned.
* **Zero-Tweet Drops:** X's backend occasionally drops timeline payloads on initial connection negotiations. The `main.py` router accounts for this by catching empty arrays and automatically retrying the GraphQL request up to 3 times before returning a 0-count response to the client.
* **Cookie Expiration:** X's session cookies (specifically `ct0`) expire periodically. If the API begins returning authentication errors or empty data unexpectedly, you will need to refresh the values in `lens.sh` with new tokens from your browser.
