import logging
import os

from flask import Blueprint, jsonify, request

from ..Db.manager import WebDB
from ..Gluetun.status import GluetunStatus
from ..Ovpn.patch import ensure_data_ciphers
from ..Util.validate import parse_int, parse_ip, parse_port, require_fields
from ..Vpgate.cache import VpngateCache
from ..Vpgate.probe import probe_node
from .docker_ops import DockerOps


api = Blueprint("api", __name__)
vpngate_cache = VpngateCache()


def _write_ovpn(path: str, config: str) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    patched = ensure_data_ciphers(config)
    tmp_path = f"{path}.tmp"
    with open(tmp_path, "w", encoding="utf-8") as handle:
        handle.write(patched)
    os.replace(tmp_path, path)


def register_routes(app, settings):
    db = WebDB(settings.db_path)
    docker_ops = DockerOps()
    gluetun_status = GluetunStatus(
        settings.gluetun_container,
        settings.ovpn_path,
        settings.gluetun_log_lines,
    )

    @api.get("/nodes")
    def list_nodes():
        source = request.args.get("source", "all")
        if source not in {"all", "auto", "manual"}:
            return jsonify({"error": "invalid source"}), 400
        nodes = db.list_nodes(source)
        return jsonify(nodes)

    @api.get("/regions")
    def list_regions():
        return jsonify({"regions": db.list_regions()})

    @api.get("/vpngate-nodes")
    def list_vpngate_nodes():
        try:
            limit = parse_int(request.args.get("limit"), settings.vpngate_limit)
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400
        if limit is None:
            limit = settings.vpngate_limit
        if limit < 0:
            return jsonify({"error": "invalid limit"}), 400
        limit = None if limit == 0 else limit
        if request.args.get("refresh") == "1":
            vpngate_cache.refresh(settings.vpngate_url)

        nodes, total = vpngate_cache.get_nodes(
            settings.vpngate_url,
            settings.vpngate_cache_ttl,
            limit,
        )
        nodes.sort(key=lambda n: (n.get("sessions", 0), -n.get("score", 0)))
        for node in nodes:
            node["source"] = "vpngate"
        return jsonify({"total": total, "items": nodes})

    @api.get("/vpngate-probe")
    def probe_vpngate_next():
        try:
            limit = parse_int(request.args.get("limit"), settings.vpngate_limit)
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400
        if limit is None:
            limit = settings.vpngate_limit
        if limit < 0:
            return jsonify({"error": "invalid limit"}), 400
        limit = None if limit == 0 else limit

        node, key, total = vpngate_cache.next_probe_candidate(
            settings.vpngate_url,
            settings.vpngate_cache_ttl,
            limit,
        )
        if not node:
            remaining = vpngate_cache.remaining_unprobed(limit)
            return jsonify({"done": True, "total": total, "remaining": remaining})

        try:
            ok = probe_node(node, settings.probe_timeout)
        except Exception:
            ok = False
        vpngate_cache.set_probe_result(key, ok)
        remaining = vpngate_cache.remaining_unprobed(limit)
        node.update({"probe_ok": ok})
        return jsonify(
            {
                "done": False,
                "node": node,
                "total": total,
                "remaining": remaining,
            }
        )

    @api.post("/manual-nodes")
    def add_manual_node():
        payload = request.get_json(silent=True) or {}
        try:
            require_fields(payload, ["ip", "port", "ovpn_config"])
            ip = parse_ip(payload.get("ip"))
            port = parse_port(payload.get("port"))
            score = parse_int(payload.get("score"), 0)
            sessions = parse_int(payload.get("sessions"), 0)
            country = (payload.get("country") or "").strip()
            ovpn_config = payload.get("ovpn_config", "").strip()
            node = {
                "ip": ip,
                "port": port,
                "score": score,
                "sessions": sessions,
                "country": country,
                "ovpn_config": ovpn_config,
                "operator": "manual",
            }
            db.add_manual_node(node)
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400
        return jsonify({"status": "ok"})

    @api.delete("/manual-nodes/<ip>")
    def delete_manual_node(ip: str):
        try:
            ip = parse_ip(ip)
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400
        db.delete_manual_node(ip)
        return jsonify({"status": "ok"})

    @api.get("/ha-policy")
    def get_policy():
        return jsonify({"strategy": db.get_policy()})

    @api.put("/ha-policy")
    def set_policy():
        payload = request.get_json(silent=True) or {}
        strategy = (payload.get("strategy") or "").strip()
        if strategy not in {"auto_first", "manual_first", "mixed"}:
            return jsonify({"error": "invalid strategy"}), 400
        db.set_policy(strategy)
        return jsonify({"status": "ok"})

    @api.get("/standby-policy")
    def get_standby_policy():
        return jsonify(db.get_standby_policy())

    @api.put("/standby-policy")
    def set_standby_policy():
        payload = request.get_json(silent=True) or {}
        region = (payload.get("region") or "").strip()
        session_order = (payload.get("session_order") or "asc").strip().lower()
        if session_order not in {"asc", "desc"}:
            return jsonify({"error": "invalid session order"}), 400
        db.set_standby_policy(region, session_order)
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
        ip = payload.get("ip")
        source = payload.get("source", "db")
        if not ip:
            return jsonify({"error": "missing ip"}), 400
        if source == "vpngate":
            ovpn_config = vpngate_cache.get_config(ip)
            if not ovpn_config:
                return jsonify({"error": "vpngate config not found"}), 404
        else:
            node = db.get_node_with_config(ip)
            if not node:
                return jsonify({"error": "node not found"}), 404
            if not node.get("ovpn_config"):
                return jsonify({"error": "ovpn_config missing"}), 400
            ovpn_config = node["ovpn_config"]
        try:
            _write_ovpn(settings.ovpn_path, ovpn_config)
            docker_ops.restart(settings.gluetun_container)
        except Exception as exc:
            logging.exception("Connect failed")
            return jsonify({"error": str(exc)}), 500
        return jsonify({"status": "ok"})

    app.register_blueprint(api, url_prefix="/api")
