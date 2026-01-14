import logging
import os

from flask import Blueprint, jsonify, request

from ..Db.manager import WebDB
from ..Gluetun.status import GluetunStatus
from ..Ovpn.patch import ensure_data_ciphers
from ..Util.validate import parse_int, parse_port, require_fields
from .docker_ops import DockerOps


api = Blueprint("api", __name__)


def _write_ovpn(path: str, config: str) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    patched = ensure_data_ciphers(config)
    tmp_path = f"{path}.tmp"
    with open(tmp_path, "w", encoding="utf-8") as handle:
        handle.write(patched)
    os.replace(tmp_path, path)


def _parse_limit(raw, default):
    try:
        limit = parse_int(raw, default)
    except ValueError as exc:
        raise ValueError(str(exc))
    if limit is None:
        limit = default
    if limit < 0:
        raise ValueError("invalid limit")
    return None if limit == 0 else limit


def register_routes(app, settings):
    db = WebDB(settings.db_path)
    docker_ops = DockerOps()
    gluetun_status = GluetunStatus(
        settings.gluetun_container,
        settings.ovpn_path,
        settings.gluetun_log_lines,
    )

    @api.get("/all-nodes")
    def list_all_nodes():
        try:
            limit = _parse_limit(request.args.get("limit"), settings.nodes_limit)
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400
        nodes = db.list_all_nodes(limit)
        total = db.count_all_nodes()
        return jsonify({"total": total, "items": nodes})

    @api.get("/enabled-nodes")
    def list_enabled_nodes():
        try:
            limit = _parse_limit(request.args.get("limit"), settings.nodes_limit)
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400
        nodes = db.list_enabled_nodes(limit)
        total = db.count_enabled_nodes()
        return jsonify({"total": total, "items": nodes})

    @api.get("/backup-nodes")
    def list_backup_nodes():
        return jsonify({"items": db.list_backup_nodes()})

    @api.put("/backup-order")
    def update_backup_order():
        payload = request.get_json(silent=True) or {}
        order = payload.get("order") or []
        if not isinstance(order, list):
            return jsonify({"error": "invalid order"}), 400
        keys = [str(item) for item in order if item]
        db.update_backup_order(keys)
        return jsonify({"status": "ok"})

    @api.get("/regions")
    def list_regions():
        return jsonify({"regions": db.list_regions()})

    @api.get("/standby-policy")
    def get_standby_policy():
        return jsonify(db.get_standby_policy())

    @api.put("/standby-policy")
    def set_standby_policy():
        payload = request.get_json(silent=True) or {}
        region = (payload.get("region") or "").strip()
        session_order = (payload.get("session_order") or "asc").strip().lower()
        exclude_official = bool(payload.get("exclude_official", False))
        if session_order not in {"asc", "desc"}:
            return jsonify({"error": "invalid session order"}), 400
        db.set_standby_policy(region, session_order, exclude_official)
        return jsonify({"status": "ok"})

    @api.get("/shadowsocks")
    def get_shadowsocks():
        return jsonify(db.get_ss_settings())

    @api.put("/shadowsocks")
    def set_shadowsocks():
        payload = request.get_json(silent=True) or {}
        try:
            require_fields(payload, ["cipher", "password", "port"])
            cipher = (payload.get("cipher") or "").strip()
            password = (payload.get("password") or "").strip()
            port = parse_port(payload.get("port"))
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400

        db.set_ss_settings(cipher, password, port)
        try:
            docker_ops.recreate_container(
                settings.gluetun_container,
                {
                    "SHADOWSOCKS": "on",
                    "SHADOWSOCKS_PASSWORD": password,
                    "SHADOWSOCKS_CIPHER": cipher,
                    "SHADOWSOCKS_LISTENING_ADDRESS": f":{port}",
                },
                port=port,
            )
            docker_ops.recreate_container(
                "vpngate-manager",
                {
                    "SHADOWSOCKS_PASSWORD": password,
                    "SHADOWSOCKS_CIPHER": cipher,
                    "SHADOWSOCKS_PORT": str(port),
                },
            )
        except Exception as exc:
            logging.exception("Shadowsocks update failed")
            return jsonify({"error": str(exc)}), 500
        return jsonify({"status": "ok"})

    @api.get("/gluetun-status")
    def get_gluetun_status():
        try:
            data = gluetun_status.snapshot()
        except Exception as exc:
            logging.exception("Gluetun status failed")
            return jsonify({"error": str(exc)}), 500
        return jsonify(data)

    @api.post("/connect")
    def connect_node():
        payload = request.get_json(silent=True) or {}
        node_key = payload.get("node_key")
        if not node_key:
            return jsonify({"error": "missing node_key"}), 400

        node = db.get_node_by_key("enabled_nodes", node_key)
        if not node:
            node = db.get_node_by_key("all_nodes", node_key)
        if not node:
            return jsonify({"error": "node not found"}), 404
        if not node.get("ovpn_config"):
            return jsonify({"error": "ovpn_config missing"}), 400

        try:
            _write_ovpn(settings.ovpn_path, node["ovpn_config"])
            docker_ops.restart(settings.gluetun_container)
            db.set_current_node(node)
        except Exception as exc:
            logging.exception("Connect failed")
            return jsonify({"error": str(exc)}), 500
        return jsonify({"status": "ok"})

    app.register_blueprint(api, url_prefix="/api")
