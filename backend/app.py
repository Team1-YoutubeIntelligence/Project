from flask import Flask, jsonify
from flask_cors import CORS

def create_app() -> Flask:
    app = Flask(__name__)
    CORS(app, resources={r"/api/*": {"origins": ["http://localhost:5173"]}})

    @app.get("/api/hello")
    def hello():
        return jsonify(message="Hello from the backend Flask on port 31337")

    @app.get("/api/health")
    def health():
        return jsonify(status="ok")

    return app

if __name__ == "__main__":
    app = create_app()
    # Bind to 0.0.0.0 so the app will work on docker/container/vms
    app.run(host="0.0.0.0", port=31337, debug=True)
