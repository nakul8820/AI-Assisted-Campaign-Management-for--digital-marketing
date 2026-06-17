import urllib.request
import json
import urllib.error

url = "http://127.0.0.1:8000/calendar/generate"
payload = {
    "brand_id": "ba392874-e9c0-42c5-b471-c770690a69f8",
    "month": 8,
    "year": 2026,
    "total_posts": 1,
    "platform_counts": {"Instagram": 1},
    "target_dates": ["2026-08-15"],
    "user_instructions": ""
}
req = urllib.request.Request(url, data=json.dumps(payload).encode(), headers={"Content-Type": "application/json", "X-API-KEY": "poc-key-2024"})
try:
    with urllib.request.urlopen(req) as response:
        print(response.read().decode())
except urllib.error.HTTPError as e:
    print(e.code, e.read().decode())
