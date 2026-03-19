"""Flask-SocketIO server for Super AIOS real-time telemetry and control."""

from __future__ import annotations

import asyncio
import logging
import os
import threading
import time
from typing import Any, Optional

from flask import Flask, jsonify, request, send_from_directory
from flask_cors import CORS
from flask_socketio import SocketIO, emit

from super_aios.config import SuperAIOSConfig
from super_aios.core.silvia import Silvia

logger = logging.getLogger(__name__)

# Resolve the frontend directory relative to this file
FRONTEND_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
    "frontend",
)


def create_app(config: Optional[SuperAIOSConfig] = None) -> tuple[Flask, SocketIO, Silvia]:
    """Create and configure the Flask-SocketIO application.

    Returns:
        Tuple of (Flask app, SocketIO instance, Silvia agent).
    """
    cfg = config or SuperAIOSConfig()

    app = Flask(__name__, static_folder=FRONTEND_DIR, static_url_path="")
    app.config["SECRET_KEY"] = "super-aios-secret"
    CORS(app, resources={r"/*": {"origins": "*"}})

    socketio = SocketIO(app, cors_allowed_origins="*", async_mode="threading")

    silvia = Silvia(cfg)
    loop = asyncio.new_event_loop()
    loop.run_until_complete(silvia.initialize())

    # --- Telemetry background thread ---

    telemetry_active = True

    def telemetry_loop() -> None:
        """Emit system telemetry every N seconds."""
        while telemetry_active:
            try:
                snapshot = silvia.system.get_system_snapshot()
                alerts = silvia.system.check_alerts()
                socketio.emit(
                    "telemetry",
                    {
                        "cpu": snapshot.cpu.model_dump(),
                        "memory": snapshot.memory.model_dump(),
                        "disks": [d.model_dump() for d in snapshot.disks],
                        "network": snapshot.network.model_dump(),
                        "uptime_seconds": snapshot.uptime_seconds,
                        "platform": snapshot.platform,
                        "hostname": snapshot.hostname,
                        "alerts": [a.model_dump() for a in alerts],
                    },
                )
            except Exception as e:
                logger.error("Telemetry error: %s", e)
            time.sleep(cfg.os_control.poll_interval)

    telemetry_thread = threading.Thread(target=telemetry_loop, daemon=True)

    # --- Static frontend routes ---

    @app.route("/")
    def index() -> Any:
        return send_from_directory(FRONTEND_DIR, "index.html")

    # --- REST API routes ---

    @app.route("/api/health")
    def health() -> Any:
        return jsonify({"status": "ok", "version": "0.1.0", "agent": "Silvia"})

    @app.route("/api/system/snapshot")
    def api_system_snapshot() -> Any:
        snapshot = silvia.system.get_system_snapshot()
        return jsonify(snapshot.model_dump())

    @app.route("/api/system/processes", methods=["POST"])
    def api_system_processes() -> Any:
        data = request.get_json(silent=True) or {}
        sort_by = data.get("sort_by", "cpu_percent")
        limit = data.get("limit", 20)
        processes = silvia.system.list_processes(sort_by=sort_by, limit=limit)
        return jsonify({"processes": [p.model_dump() for p in processes]})

    @app.route("/api/system/kill", methods=["POST"])
    def api_system_kill() -> Any:
        data = request.get_json(silent=True) or {}
        pid = data.get("pid")
        if pid is None:
            return jsonify({"error": "pid is required"}), 400
        killed = silvia.system.kill_process(pid)
        return jsonify({"killed": killed})

    @app.route("/api/memory/store", methods=["POST"])
    def api_memory_store() -> Any:
        data = request.get_json(silent=True) or {}
        content = data.get("content", "")
        if not content:
            return jsonify({"error": "content is required"}), 400
        metadata = data.get("metadata")
        memory_id = data.get("id")
        stored_id = silvia.memory.store(content, memory_id=memory_id, metadata=metadata)
        return jsonify({"id": stored_id})

    @app.route("/api/memory/query", methods=["POST"])
    def api_memory_query() -> Any:
        data = request.get_json(silent=True) or {}
        query = data.get("query", "")
        if not query:
            return jsonify({"error": "query is required"}), 400
        n_results = data.get("n_results", 10)
        results = silvia.memory.query(query, n_results=n_results)
        return jsonify({"results": [r.model_dump() for r in results]})

    @app.route("/api/memory", methods=["GET"])
    def api_memory_list() -> Any:
        limit = request.args.get("limit", 100, type=int)
        offset = request.args.get("offset", 0, type=int)
        entries = silvia.memory.list_entries(limit=limit, offset=offset)
        return jsonify({
            "entries": [e.model_dump() for e in entries],
            "count": silvia.memory.count(),
        })

    @app.route("/api/memory/<memory_id>", methods=["DELETE"])
    def api_memory_delete(memory_id: str) -> Any:
        deleted = silvia.memory.delete(memory_id)
        return jsonify({"deleted": deleted})

    @app.route("/api/agents")
    def api_agents() -> Any:
        info = silvia.get_info()
        return jsonify({"agents": [info.model_dump()]})

    @app.route("/api/settings", methods=["GET"])
    def api_settings_list() -> Any:
        entries = silvia.db.list_settings()
        return jsonify({"settings": [e.model_dump() for e in entries]})

    @app.route("/api/settings", methods=["POST"])
    def api_settings_set() -> Any:
        data = request.get_json(silent=True) or {}
        key = data.get("key", "")
        value = data.get("value")
        category = data.get("category", "general")
        if not key:
            return jsonify({"error": "key is required"}), 400
        silvia.db.set(key, value, category=category)
        return jsonify({"ok": True})

    @app.route("/api/settings/<key>", methods=["GET"])
    def api_settings_get(key: str) -> Any:
        value = silvia.db.get(key)
        return jsonify({"key": key, "value": value})

    @app.route("/api/settings/<key>", methods=["DELETE"])
    def api_settings_delete(key: str) -> Any:
        deleted = silvia.db.delete_setting(key)
        return jsonify({"deleted": deleted})

    # --- SocketIO event handlers ---

    @socketio.on("connect")
    def on_connect() -> None:
        logger.info("Client connected")
        emit("connected", {"agent": "Silvia", "status": "online"})

    @socketio.on("disconnect")
    def on_disconnect() -> None:
        logger.info("Client disconnected")

    @socketio.on("request_snapshot")
    def on_request_snapshot() -> None:
        snapshot = silvia.system.get_system_snapshot()
        emit("telemetry", {
            "cpu": snapshot.cpu.model_dump(),
            "memory": snapshot.memory.model_dump(),
            "disks": [d.model_dump() for d in snapshot.disks],
            "network": snapshot.network.model_dump(),
            "uptime_seconds": snapshot.uptime_seconds,
            "platform": snapshot.platform,
            "hostname": snapshot.hostname,
            "alerts": [],
        })

    @socketio.on("request_processes")
    def on_request_processes(data: Any = None) -> None:
        if data is None:
            data = {}
        sort_by = data.get("sort_by", "cpu_percent") if isinstance(data, dict) else "cpu_percent"
        limit = data.get("limit", 20) if isinstance(data, dict) else 20
        processes = silvia.system.list_processes(sort_by=sort_by, limit=limit)
        emit("processes", {"processes": [p.model_dump() for p in processes]})

    @socketio.on("kill_process")
    def on_kill_process(data: Any) -> None:
        pid = data.get("pid") if isinstance(data, dict) else None
        if pid is None:
            emit("error", {"message": "pid is required"})
            return
        killed = silvia.system.kill_process(pid)
        emit("process_killed", {"pid": pid, "killed": killed})

    @socketio.on("chat")
    def on_chat(data: Any) -> None:
        message = data.get("message", "") if isinstance(data, dict) else ""
        if not message:
            emit("error", {"message": "message is required"})
            return
        try:
            context = data.get("context", "") if isinstance(data, dict) else ""
            response = loop.run_until_complete(silvia.llm.think(message, context=context))
            emit("chat_response", {"response": response})
        except Exception as e:
            logger.error("Chat error: %s", e)
            emit("chat_response", {
                "response": f"[Silvia offline] Ollama not available: {e}",
                "error": True,
            })

    @socketio.on("memory_store")
    def on_memory_store(data: Any) -> None:
        content = data.get("content", "") if isinstance(data, dict) else ""
        if not content:
            emit("error", {"message": "content is required"})
            return
        metadata = data.get("metadata") if isinstance(data, dict) else None
        stored_id = silvia.memory.store(content, metadata=metadata)
        emit("memory_stored", {"id": stored_id})

    @socketio.on("memory_query")
    def on_memory_query(data: Any) -> None:
        query = data.get("query", "") if isinstance(data, dict) else ""
        if not query:
            emit("error", {"message": "query is required"})
            return
        n = data.get("n_results", 5) if isinstance(data, dict) else 5
        results = silvia.memory.query(query, n_results=n)
        emit("memory_results", {"results": [r.model_dump() for r in results]})

    # Start telemetry thread
    telemetry_thread.start()

    return app, socketio, silvia


def run_server(config: Optional[SuperAIOSConfig] = None) -> None:
    """Run the Super AIOS server."""
    cfg = config or SuperAIOSConfig()
    app, socketio, _silvia = create_app(cfg)

    logger.info(
        "Super AIOS server starting on %s:%d",
        cfg.api.host,
        cfg.api.port,
    )
    socketio.run(
        app,
        host=cfg.api.host,
        port=cfg.api.port,
        debug=cfg.api.debug,
        allow_unsafe_werkzeug=True,
    )
