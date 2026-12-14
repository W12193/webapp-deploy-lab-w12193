"""Flask Web 应用：与 Node 版接口、页面、行为完全一致。"""

from __future__ import annotations

import os
import time
from datetime import datetime, timezone

from flask import Flask, jsonify, request, send_from_directory

import config
from store import create_store

START_TIME = time.monotonic()


def create_app() -> Flask:
    # 兼容两种目录结构：标准 static/ 子目录，或前端文件平铺在根目录（如 GitHub 网页上传）
    base_dir = os.path.dirname(os.path.abspath(__file__))
    static_dir = "static" if os.path.isdir(os.path.join(base_dir, "static")) else "."
    app = Flask(__name__, static_folder=static_dir, static_url_path="")
    # Flask 2.3+ 用 app.json 配置；保持中文可读、字段顺序与 Node 版一致
    app.json.ensure_ascii = False
    app.json.sort_keys = False
    store = create_store()

    @app.get("/")
    def index():
        return send_from_directory(app.static_folder, "index.html")

    @app.get("/health")
    def health():
        return jsonify({
            "status": "ok",
            "version": config.APP_VERSION,
            "platform": config.PLATFORM,
            "storage": config.STORAGE,
            "uptimeSeconds": round(time.monotonic() - START_TIME),
            "checkedAt": datetime.now(timezone.utc).isoformat(),
        })

    @app.get("/api/meta")
    def meta():
        return jsonify({
            "platform": config.PLATFORM,
            "storage": config.STORAGE,
            "nodeEnv": config.APP_ENV,
            "version": config.APP_VERSION,
            "startedAt": config.STARTED_AT,
            "uptimeSeconds": round(time.monotonic() - START_TIME),
        })

    @app.get("/api/tasks")
    def list_tasks():
        return jsonify({"items": store.list()})

    @app.post("/api/tasks")
    def create_task():
        payload = request.get_json(silent=True) or {}
        title = payload.get("title") if isinstance(payload, dict) else None
        if not isinstance(title, str) or not title.strip() or len(title.strip()) > 120:
            return jsonify(error="title is required and must be within 120 characters"), 400
        return jsonify(store.create(title.strip())), 201

    @app.patch("/api/tasks/<task_id>")
    def update_task(task_id: str):
        payload = request.get_json(silent=True) or {}
        if not isinstance(payload, dict):
            return jsonify(error="invalid body"), 400
        patch: dict[str, object] = {}
        if "title" in payload:
            title = payload["title"]
            if not isinstance(title, str) or not title.strip() or len(title.strip()) > 120:
                return jsonify(error="invalid title"), 400
            patch["title"] = title.strip()
        if "done" in payload:
            if not isinstance(payload["done"], bool):
                return jsonify(error="invalid done"), 400
            patch["done"] = payload["done"]
        if not patch:
            return jsonify(error="nothing to update"), 400
        task = store.update(task_id, patch)
        if task is None:
            return jsonify(error="task not found"), 404
        return jsonify(task)

    @app.delete("/api/tasks/<task_id>")
    def delete_task(task_id: str):
        if not store.remove(task_id):
            return jsonify(error="task not found"), 404
        return "", 204

    @app.errorhandler(404)
    def not_found(_error):
        if request.path.startswith("/api/") or request.path == "/health":
            return jsonify(error="not found"), 404
        return "404 Not Found", 404, {"Content-Type": "text/plain; charset=utf-8"}

    @app.errorhandler(500)
    def internal_error(_error):
        return jsonify(error="internal server error"), 500

    return app


if __name__ == "__main__":
    create_app().run(host=config.HOST, port=config.PORT, debug=False)
