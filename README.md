# Odds Normalizer API

Run with Docker:
- `docker build -t odds-api .`
- `docker run --rm -p 8000:8000 odds-api`

Example request (works in curl or Postman once the server is running):
```bash
curl -X POST http://localhost:8000/odds \
  -H "Content-Type: application/json" \
  -d '{
    "url": "https://www.espn.com/nfl/odds",
    "wait_ms": 4000,
    "wait_for_selector": "table",
    "wait_for_selector_timeout_ms": 12000,
    "navigation_timeout_ms": 20000,
    "user_agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
  }'
```
In Postman, paste that JSON into the body (raw, application/json) and send to `http://localhost:8000/odds`.
