"""Flowstate AI Traffic Operations backend.

The demo data provider is intentionally isolated from the Flask routes so it can
be replaced later with camera, signal-controller, or computer-vision services.
"""

from __future__ import annotations

import os
import random
import threading
import time
import webbrowser
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from flask import Flask, jsonify, request, send_from_directory

from ai_services import detect_accident, predict_congestion, recommend_signal_timing, vehicle_detector
from llm_service import operator_llm

BASE_DIR = Path(__file__).resolve().parent
app = Flask(__name__, static_folder=str(BASE_DIR), static_url_path="")
app.config.update(JSON_SORT_KEYS=False, SEND_FILE_MAX_AGE_DEFAULT=3600)
app.config["MAX_CONTENT_LENGTH"] = 12 * 1024 * 1024


@dataclass(frozen=True, slots=True)
class DashboardSnapshot:
    """Small, serializable snapshot consumed by the dashboard UI."""

    updated_at: str
    network_health: int
    active_vehicles: int
    avg_speed: float
    detected_incidents: int
    signal_mode: str
    intersections_monitored: int
    camera_uptime: float
    managed_roadways_km: float
    forecast: dict[str, Any]


class DemoTrafficProvider:
    """Fast in-memory provider that gives stable values between refreshes."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._snapshot = self._create_snapshot()
        self._created_at = time.monotonic()

    def snapshot(self) -> DashboardSnapshot:
        # Refresh every 30 seconds, matching the browser polling interval.
        if time.monotonic() - self._created_at < 30:
            return self._snapshot
        with self._lock:
            if time.monotonic() - self._created_at >= 30:
                self._snapshot = self._create_snapshot()
                self._created_at = time.monotonic()
            return self._snapshot

    @staticmethod
    def _create_snapshot() -> DashboardSnapshot:
        return DashboardSnapshot(
            updated_at=datetime.now(UTC).isoformat(timespec="seconds"),
            network_health=random.randint(90, 95),
            active_vehicles=random.randint(18_100, 18_800),
            avg_speed=round(random.uniform(33.2, 36.4), 1),
            detected_incidents=3,
            signal_mode="adaptive",
            intersections_monitored=24,
            camera_uptime=96.4,
            managed_roadways_km=12.8,
            forecast={"flow": 84, "peak": "5:30 PM", "level": "Low congestion"},
        )


traffic_provider = DemoTrafficProvider()


@app.after_request
def add_response_headers(response):
    """Add lightweight defaults suitable for a local dashboard deployment."""
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
    if response.content_type.startswith("application/json"):
        response.headers["Cache-Control"] = "no-store"
    return response


@app.get("/")
def index():
    return send_from_directory(BASE_DIR, "index.html")


@app.get("/api/dashboard")
def dashboard():
    return jsonify(asdict(traffic_provider.snapshot()))


@app.get("/api/health")
def health():
    return jsonify(
        {
            "status": "ok",
            "service": "flowstate",
            "timestamp": datetime.now(UTC).isoformat(timespec="seconds"),
        }
    )


@app.get("/api/ai/status")
def ai_status():
    return jsonify({"vehicle_detector": vehicle_detector.status(), "operator_llm": operator_llm.status(), "capabilities": ["vehicle_detection", "congestion_prediction", "accident_detection", "signal_timing", "operator_summary"]})


@app.get("/api/config")
def public_config():
    return jsonify({"google_maps_api_key": os.getenv("GOOGLE_MAPS_API_KEY", "")})


@app.post("/api/ai/vehicles")
def ai_vehicles():
    image = request.files.get("image")
    if image is None or not image.filename:
        return jsonify({"error": "Upload an image using the 'image' field."}), 400
    return jsonify(vehicle_detector.detect(image.read()))


@app.post("/api/ai/congestion")
def ai_congestion():
    payload = request.get_json(silent=True) or {}
    try:
        vehicle_count = int(payload.get("vehicle_count", 0))
        average_speed = float(payload.get("average_speed_kmh", 0))
    except (TypeError, ValueError):
        return jsonify({"error": "vehicle_count and average_speed_kmh must be numbers."}), 400
    return jsonify(predict_congestion(vehicle_count, average_speed, payload.get("history")))


@app.post("/api/ai/accident")
def ai_accident():
    return jsonify(detect_accident(request.get_json(silent=True) or {}))


@app.post("/api/ai/signal-recommendation")
def ai_signal_recommendation():
    payload = request.get_json(silent=True) or {}
    queues = payload.get("approach_queues", {})
    if not isinstance(queues, dict):
        return jsonify({"error": "approach_queues must be an object of approach names to queue counts."}), 400
    return jsonify(recommend_signal_timing(queues))


@app.post("/api/ai/operator-summary")
def ai_operator_summary():
    return jsonify(operator_llm.summarize(request.get_json(silent=True) or {}))


@app.errorhandler(404)
def not_found(_error):
    return jsonify({"error": "Not found"}), 404


@app.errorhandler(500)
def server_error(_error):
    app.logger.exception("Unhandled server error")
    return jsonify({"error": "Internal server error"}), 500


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "5000"))
    host = os.environ.get("HOST", "127.0.0.1")

    # Makes VS Code's Run Python File button open the working dashboard automatically.
    # Set AUTO_OPEN_BROWSER=0 when running headlessly or from a server.
    if os.environ.get("AUTO_OPEN_BROWSER", "1") != "0":
        threading.Timer(1.0, lambda: webbrowser.open_new_tab(f"http://{host}:{port}/")).start()

    app.run(host=host, port=port, debug=False)
