# Flowstate AI Traffic Operations

Python-powered traffic operations dashboard with a Flask API.

## Run locally

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python app.py
```

Open http://127.0.0.1:5000 in a browser.

The dashboard reads a live-style snapshot from `/api/dashboard` and checks service health at `/api/health`.

## Optional Hugging Face AI features

Install the heavier computer-vision dependencies only when you want local model inference:

```powershell
pip install -r requirements-ai.txt
$env:HF_VEHICLE_MODEL = "Perception365/VehicleNet-Y26x"
```

The model is loaded lazily on the first request to `/api/ai/vehicles`. The model card documents Ultralytics usage and access conditions; review its license and usage terms before deployment. If the optional packages or model access are unavailable, the API returns a clear fallback status instead of taking down the dashboard.

For Google Maps, create a restricted Maps JavaScript API key and set it before starting Flask:

```powershell
$env:GOOGLE_MAPS_API_KEY = "your-restricted-browser-key"
```

The dashboard can use the Google map and traffic layer when the key is present, and keeps the built-in map fallback when it is not. Google requires an API key and recommends application restrictions for Maps JavaScript API usage.

For the operator LLM, install [requirements-llm.txt](requirements-llm.txt) and set a Hugging Face token:

```powershell
pip install -r requirements-llm.txt
$env:HF_TOKEN = "hf_your_token"
$env:HF_LLM_MODEL = "Qwen/Qwen2.5-7B-Instruct"
```

The Control room button calls `/api/ai/operator-summary`, which uses Hugging Face InferenceClient when configured and an explainable local summary otherwise.

AI endpoints:

- `GET /api/ai/status`
- `POST /api/ai/vehicles` with multipart field `image`
- `POST /api/ai/congestion` with `{ "vehicle_count": 120, "average_speed_kmh": 28 }`
- `POST /api/ai/accident` with collision/deceleration signals
- `POST /api/ai/signal-recommendation` with `{ "approach_queues": { "north": 18, "east": 7 } }`
