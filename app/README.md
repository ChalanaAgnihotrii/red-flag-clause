# app

A FastAPI service around the review agent. Salesforce and the demo page will call it.

| Request | What it does | Key needed |
|---|---|---|
| `GET /health` | Says the service is running | No |
| `GET /samples` | Lists the invented contracts | No |
| `POST /reviews` | Starts reading one of them | Yes |
| `GET /reviews/{id}` | Status, risks with their quotes, and the draft reply | Yes |
| `POST /reviews/{id}/decision` | Approve, redraft or stop | Yes |
| `POST /reviews/{id}/retry` | Continues a failed review from the step that failed | Yes |

## Try it

Start a model first (see [agent](../agent/README.md)) and set `MODEL_URL` and `MODEL_NAME`. Then choose any key of 16 characters or more:

```bash
export API_KEY=choose-a-long-random-value       # Mac or Linux
$env:API_KEY="choose-a-long-random-value"       # Windows PowerShell
uvicorn --factory app.main:from_env --port 8080
```

Open <http://localhost:8080/docs>, press **Authorize** and enter the key. Then:

1. Run `POST /reviews` with `{"sample_id": "01", "brand": "Example Glow Skincare", "creator": "Asha"}` and copy the `id`.
2. Run `GET /reviews/{id}` until `status` changes from `working` to `waiting`. Without a GPU this takes a few minutes.
3. Read the draft, then send your decision with its `draft_id`.

## Why it works this way

- **Start, then ask again.** Reading takes minutes, and web requests time out long before that. So the first request only starts the work.
- **One review at a time.** The model handles one question at a time. Up to 10 reviews can wait, and then new ones are refused with code 429.
- **`draft_id`.** An approval must name the draft it is for. If the draft changed in the meantime, the approval is refused.
- **Sample contracts only.** There is no way to send your own contract, because people would upload confidential files.
- **Restarts.** A waiting review stays available. One that was being read shows as `failed` and can be retried.

**Status:** working on one computer with SQLite. Run it as a single process: the queue is kept in memory. Postgres, Docker and hosting are planned. One key is shared by all callers, so there are no separate user accounts.
