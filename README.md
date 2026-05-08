# DENFIS Flask API

Production-ready REST API for the DENFIS accident severity prediction model.  
Built with Flask + Gunicorn, designed to be deployed separately from the frontend.

---

## Endpoints

| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/health` | Liveness probe — returns model info |
| POST | `/api/predict` | Run a severity prediction |

### POST `/api/predict`

**Request body (JSON):**
```json
{
  "temperature": 72.0,
  "visibility": 8.5,
  "humidity": 55.0
}
```

**Response:**
```json
{
  "severity": 1.45,
  "severity_label": "Low",
  "severity_band": "1–2",
  "inputs": {
    "temperature": 72.0,
    "visibility": 8.5,
    "humidity": 55.0
  }
}
```

**`severity_label`** maps to what your frontend already expects:  
`"Low"` | `"Medium"` | `"High"`

---

## Project structure

```
flask-api/
├── app.py              # Flask app factory + routes
├── wsgi.py             # Gunicorn entry point
├── Procfile            # For Render / Railway / Heroku
├── render.yaml         # One-click Render deploy config
├── requirements.txt
├── .env.example
├── .gitignore
└── model/
    ├── __init__.py
    ├── model.pkl       # Trained DENFIS model + scaler
    └── train_model.py  # DENFIS implementation (used by app.py)
```

---

## Local development

```bash
# 1. Create a virtual environment
python -m venv venv
source venv/bin/activate   # Windows: venv\Scripts\activate

# 2. Install dependencies
pip install -r requirements.txt

# 3. Set environment variables
cp .env.example .env
# Edit .env — set ALLOWED_ORIGINS to your frontend dev URL

# 4. Run development server
python app.py
# → http://localhost:5000

# 5. Test
curl http://localhost:5000/api/health
curl -X POST http://localhost:5000/api/predict \
     -H "Content-Type: application/json" \
     -d '{"temperature": 72, "visibility": 10, "humidity": 65}'
```

---

## Deploy to Render (recommended — free tier available)

1. Push this folder to a **new GitHub repo** (separate from the frontend)
2. Go to [render.com](https://render.com) → New → Web Service
3. Connect the repo — Render detects `render.yaml` automatically
4. Set the `ALLOWED_ORIGINS` environment variable in the Render dashboard:
   ```
   https://your-site.vercel.app
   ```
5. Deploy — your API URL will be `https://denfis-api.onrender.com`

---

## Link with the Vercel frontend

In your **frontend repo**, set the Vercel environment variable:

```
VITE_API_URL = https://denfis-api.onrender.com/api/predict
```

Go to: Vercel Dashboard → Your Project → Settings → Environment Variables

The frontend's `App.tsx` already reads `import.meta.env.VITE_API_URL` — no code changes needed.

---

## Environment variables

| Variable | Default | Description |
|----------|---------|-------------|
| `ALLOWED_ORIGINS` | `http://localhost:5173,http://localhost:3000` | Comma-separated list of allowed CORS origins |
| `PORT` | `5000` | HTTP port (set automatically by Render/Railway) |

---

## Deploying to other platforms

**Railway:**
```
Build: pip install -r requirements.txt
Start: gunicorn wsgi:app --workers 2 --threads 2 --timeout 120 --bind 0.0.0.0:$PORT
```

**Fly.io:**
```bash
fly launch
fly secrets set ALLOWED_ORIGINS=https://your-site.vercel.app
fly deploy
```
