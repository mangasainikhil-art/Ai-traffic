"""Optional Hugging Face integrations and deterministic traffic decision logic."""

from __future__ import annotations

import io
import os
from dataclasses import dataclass
from typing import Any


@dataclass(slots=True)
class VehicleDetectionService:
    """Lazy-load the configured Hugging Face/Ultralytics detector on first use."""

    model_id: str = "Perception365/VehicleNet-Y26x"
    _model: Any = None
    _load_error: str | None = None

    def status(self) -> dict[str, Any]:
        return {
            "model": self.model_id,
            "provider": "huggingface + ultralytics",
            "loaded": self._model is not None,
            "available": self._load_error is None,
            "error": self._load_error,
        }

    def _load(self) -> Any:
        if self._model is not None:
            return self._model
        if self._load_error:
            return None
        try:
            from ultralytics import YOLO

            self._model = YOLO(self.model_id)
        except Exception as exc:  # Optional dependency/model access must not break Flask.
            self._load_error = f"Vehicle model unavailable: {exc.__class__.__name__}"
        return self._model

    def detect(self, image_bytes: bytes) -> dict[str, Any]:
        model = self._load()
        if model is None:
            return {"mode": "fallback", "status": self.status(), "detections": []}

        try:
            from PIL import Image

            image = Image.open(io.BytesIO(image_bytes)).convert("RGB")
            result = model.predict(source=image, verbose=False)[0]
            names = result.names
            detections = []
            for box in result.boxes:
                class_id = int(box.cls[0])
                detections.append(
                    {
                        "label": names[class_id],
                        "confidence": round(float(box.conf[0]), 3),
                        "box": [round(float(value), 1) for value in box.xyxy[0].tolist()],
                    }
                )
            return {
                "mode": "huggingface",
                "status": self.status(),
                "vehicle_count": len(detections),
                "by_type": _count_labels(detection["label"] for detection in detections),
                "detections": detections,
            }
        except Exception as exc:
            return {
                "mode": "fallback",
                "status": {**self.status(), "error": f"Inference failed: {exc.__class__.__name__}"},
                "detections": [],
            }


def _count_labels(labels: Any) -> dict[str, int]:
    counts: dict[str, int] = {}
    for label in labels:
        counts[label] = counts.get(label, 0) + 1
    return counts


def predict_congestion(vehicle_count: int, average_speed_kmh: float, history: list[float] | None = None) -> dict[str, Any]:
    """Small explainable baseline that can later be replaced by a time-series model."""
    history = history or []
    density_score = min(vehicle_count / 250, 1.0)
    speed_score = max(0.0, min((45 - average_speed_kmh) / 45, 1.0))
    trend_score = max(0.0, min((sum(history[-3:]) / max(len(history[-3:]), 1)) / 100, 1.0))
    score = round((density_score * 0.45 + speed_score * 0.4 + trend_score * 0.15) * 100)
    level = "Low" if score < 35 else "Medium" if score < 68 else "High"
    return {"level": level, "score": score, "inputs": {"vehicle_count": vehicle_count, "average_speed_kmh": average_speed_kmh}}


def detect_accident(payload: dict[str, Any]) -> dict[str, Any]:
    collision_score = float(payload.get("collision_score", 0))
    stopped = int(payload.get("stopped_vehicle_count", 0))
    deceleration = float(payload.get("sudden_deceleration", 0))
    risk = min(100, round(collision_score * 70 + min(stopped, 3) * 8 + min(deceleration / 10, 1) * 22))
    return {"incident": risk >= 60, "risk_score": risk, "review_required": risk >= 35}


def recommend_signal_timing(approach_queues: dict[str, int]) -> dict[str, Any]:
    if not approach_queues:
        return {"mode": "adaptive", "recommended_approach": None, "green_seconds": 30}
    approach, queue = max(approach_queues.items(), key=lambda item: item[1])
    green_seconds = max(20, min(90, 25 + int(queue * 2.5)))
    return {"mode": "adaptive", "recommended_approach": approach, "queue": queue, "green_seconds": green_seconds}


vehicle_detector = VehicleDetectionService(model_id=os.getenv("HF_VEHICLE_MODEL", "Perception365/VehicleNet-Y26x"))
