import os
import logging
import numpy as np
from flask import Flask, request, jsonify
from flask_cors import CORS

from model.train_model import load_model

# ── Logging ──────────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(message)s",
)
logger = logging.getLogger(__name__)

# ── App factory ──────────────────────────────────────────────────────────────
def create_app() -> Flask:
    app = Flask(__name__)

    # CORS: allow the deployed frontend origin + localhost for dev
    allowed_origins = os.getenv(
        "ALLOWED_ORIGINS",
        "http://localhost:5173,http://localhost:3000",
    ).split(",")

    CORS(app, resources={r"/api/*": {"origins": [o.strip() for o in allowed_origins]}})

    # ── Load model once at startup ────────────────────────────────────────
    model_path = os.path.join(os.path.dirname(__file__), "model", "model.pkl")
    try:
        MODEL, SCALER, METRICS, META = load_model(model_path)
        logger.info("Model loaded — rules: %d", META["n_rules"])
        app.config["MODEL"]   = MODEL
        app.config["SCALER"]  = SCALER
        app.config["METRICS"] = METRICS
        app.config["META"]    = META
    except FileNotFoundError as exc:
        logger.critical("model.pkl not found: %s", exc)
        raise

    # ── Routes ────────────────────────────────────────────────────────────

    @app.get("/api/health")
    def health():
        """Liveness probe for Render / Railway / Fly.io health checks."""
        meta = app.config["META"]
        return jsonify({
            "status":   "ok",
            "model":    "DENFIS",
            "rules":    meta["n_rules"],
            "features": meta["feature_cols"],
        }), 200

    @app.post("/api/predict")
    def predict():
        """
        POST /api/predict
        Body (JSON):
            { "temperature": float, "visibility": float, "humidity": float }

        Response:
            {
              "severity":       float,   # 1.0 – 4.0
              "severity_label": str,     # "Low" | "Medium" | "High"
              "severity_band":  str,     # "1–2" | "2–3" | "3–4"
              "inputs": { ... }          # echo of validated inputs
            }
        """
        if not request.is_json:
            return jsonify({"error": "Request must be JSON"}), 415

        data = request.get_json(silent=True) or {}

        # ── Validate ──────────────────────────────────────────────────────
        errors = {}
        try:
            temperature = float(data["temperature"])
        except (KeyError, TypeError, ValueError):
            errors["temperature"] = "Required float"

        try:
            visibility = float(data["visibility"])
        except (KeyError, TypeError, ValueError):
            errors["visibility"] = "Required float"

        try:
            humidity = float(data["humidity"])
        except (KeyError, TypeError, ValueError):
            errors["humidity"] = "Required float"

        if errors:
            return jsonify({"error": "Validation failed", "fields": errors}), 422

        # ── Range checks ──────────────────────────────────────────────────
        range_errors = {}
        if not (-60.0 <= temperature <= 160.0):
            range_errors["temperature"] = "Must be between -60 and 160 °F"
        if not (0.0 <= visibility <= 10.0):
            range_errors["visibility"] = "Must be between 0 and 10 miles"
        if not (0.0 <= humidity <= 100.0):
            range_errors["humidity"] = "Must be between 0 and 100 %"

        if range_errors:
            return jsonify({"error": "Out-of-range values", "fields": range_errors}), 422

        # ── Inference ─────────────────────────────────────────────────────
        try:
            model  = app.config["MODEL"]
            scaler = app.config["SCALER"]

            x_norm = scaler.transform([[temperature, visibility, humidity]])[0]
            y_norm = model.predict_one(x_norm)
            severity = float(np.clip(y_norm * 3.0 + 1.0, 1.0, 4.0))

            label = _severity_label(severity)
            band  = _severity_band(severity)

            logger.info(
                "predict  temp=%.1f vis=%.1f hum=%.1f  → %.3f (%s)",
                temperature, visibility, humidity, severity, label,
            )

            return jsonify({
                "severity":       round(severity, 3),
                "severity_label": label,
                "severity_band":  band,
                "inputs": {
                    "temperature": temperature,
                    "visibility":  visibility,
                    "humidity":    humidity,
                },
            }), 200

        except Exception as exc:
            logger.exception("Inference error: %s", exc)
            return jsonify({"error": "Internal inference error"}), 500

    # ── 404 / 405 JSON handlers ───────────────────────────────────────────
    @app.errorhandler(404)
    def not_found(_):
        return jsonify({"error": "Endpoint not found"}), 404

    @app.errorhandler(405)
    def method_not_allowed(_):
        return jsonify({"error": "Method not allowed"}), 405

    return app


# ── Helpers ──────────────────────────────────────────────────────────────────
def _severity_label(severity: float) -> str:
    if severity < 2.0:
        return "Low"
    if severity < 3.0:
        return "Medium"
    return "High"


def _severity_band(severity: float) -> str:
    if severity < 2.0:
        return "1–2"
    if severity < 3.0:
        return "2–3"
    return "3–4"


# ── Entry point ──────────────────────────────────────────────────────────────
app = create_app()

if __name__ == "__main__":
    port = int(os.getenv("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=False)
