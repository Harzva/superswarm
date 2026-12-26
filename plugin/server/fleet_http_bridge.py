#!/usr/bin/env python3
"""Zero-dependency localhost-only HTTP bridge & snapshot exporter for SuperSwarm SSS v2 Fleets.

Provides:
  - `export-snapshot --out <json>`: atomic static snapshot JSON for EdgeDeck offline WebView
  - `serve --port 3868`: loopback-only (127.0.0.1) HTTP server exposing live fleet data,
    whitelisted screenshot assets, and confirmation-gated fleet actions.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import sys
import tempfile
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

SERVER_DIR = Path(__file__).resolve().parent
if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))

import mcp_server  # noqa: E402
import swarm_scanner  # noqa: E402

BRIDGE_VERSION = "2.0.0"
DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 3868
ALLOWED_HOSTS = frozenset({"127.0.0.1", "localhost"})
MAX_POST_BYTES = 65_536

RE_LOOPBACK_ORIGIN = re.compile(r"^https?://(127\.0\.0\.1|localhost)(:\d+)?$", re.IGNORECASE)

IMAGE_MIME_TYPES: Dict[str, str] = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
}


def _now_iso() -> str:
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _validate_loopback_host(host: str) -> str:
    cleaned = str(host or DEFAULT_HOST).strip()
    if cleaned not in ALLOWED_HOSTS:
        raise ValueError(
            f"Refusing to bind non-loopback host '{cleaned}'. Only 127.0.0.1 / localhost is permitted."
        )
    return "127.0.0.1"


def build_snapshot_payload(
    brain_root: Optional[Path] = None,
    fleets_registry: Optional[Path] = None,
    fleet_id: Optional[str] = None,
    swarm_id: Optional[str] = None,
    source: str = "snapshot",
    query_rpc: bool = False,
) -> Dict[str, Any]:
    fleets = swarm_scanner.scan_fleets(
        brain_root=brain_root,
        fleets_registry=fleets_registry,
        query_rpc=query_rpc,
    )
    active: Optional[Dict[str, Any]] = None
    if fleet_id:
        active = next((f for f in fleets if f.get("fleet_id") == fleet_id), None)
    if active is None and swarm_id:
        active = swarm_scanner.find_active_fleet(fleets, swarm_id)
    if active is None and fleets:
        active = fleets[0]
    return {
        "ok": True,
        "schema": swarm_scanner.FLEET_SNAPSHOT_SCHEMA,
        "generated_at": _now_iso(),
        "source": source,
        "fleet_count": len(fleets),
        "fleets": fleets,
        "active_fleet": active,
    }


def export_snapshot(
    out_path: Path,
    brain_root: Optional[Path] = None,
    fleets_registry: Optional[Path] = None,
    query_rpc: bool = False,
    pretty: bool = True,
) -> Dict[str, Any]:
    payload = build_snapshot_payload(
        brain_root=brain_root,
        fleets_registry=fleets_registry,
        source="snapshot",
        query_rpc=query_rpc,
    )
    target = Path(out_path).expanduser()
    target.parent.mkdir(parents=True, exist_ok=True)
    text = (
        json.dumps(payload, ensure_ascii=False, indent=2)
        if pretty
        else json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    ) + "\n"
    fd, tmp_name = tempfile.mkstemp(prefix=".fleet-snapshot-", suffix=".tmp", dir=str(target.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(text)
        os.chmod(tmp_name, 0o644)
        os.replace(tmp_name, str(target))
    except Exception:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise
    return payload


def _resolve_whitelisted_asset(
    fleet_id: str,
    slice_id: str,
    idx: int,
    brain_root: Optional[Path] = None,
    fleets_registry: Optional[Path] = None,
) -> Optional[Tuple[Path, str]]:
    if idx < 0 or not fleet_id or not swarm_scanner.RE_SLICE_SAFE.match(slice_id):
        return None
    fleets = swarm_scanner.scan_fleets(
        brain_root=brain_root,
        fleets_registry=fleets_registry,
        query_rpc=False,
    )
    fleet = next((f for f in fleets if f.get("fleet_id") == fleet_id), None)
    if not fleet:
        return None
    session = next((s for s in (fleet.get("sessions") or []) if s.get("slice") == slice_id), None)
    if not session:
        return None
    shots = session.get("screenshots") or []
    if idx >= len(shots):
        return None
    raw_path = str((shots[idx] or {}).get("path") or "").strip()
    if not raw_path:
        return None
    asset_path = Path(raw_path).expanduser().resolve()
    mime = IMAGE_MIME_TYPES.get(asset_path.suffix.lower())
    if not mime or not asset_path.is_file():
        return None
    return (asset_path, mime)


class FleetBridgeServer(ThreadingHTTPServer):
    allow_reuse_address = True

    def __init__(
        self,
        server_address: Tuple[str, int],
        handler_cls: Any,
        *,
        brain_root: Optional[Path] = None,
        fleets_registry: Optional[Path] = None,
        snapshot_out: Optional[Path] = None,
        query_rpc: bool = False,
    ) -> None:
        self.brain_root = brain_root
        self.fleets_registry = fleets_registry
        self.snapshot_out = snapshot_out
        self.query_rpc = query_rpc
        super().__init__(server_address, handler_cls)


class FleetBridgeHandler(BaseHTTPRequestHandler):
    server: FleetBridgeServer  # type: ignore[assignment]

    def log_message(self, format: str, *args: Any) -> None:
        if os.environ.get("SUPERSWARM_BRIDGE_QUIET", "0") == "1":
            return
        sys.stderr.write(f"[fleet-bridge] {self.address_string()} - {format % args}\n")
        sys.stderr.flush()

    def _cors_origin(self) -> Optional[str]:
        origin = str(self.headers.get("Origin") or "").strip()
        if not origin:
            return None
        if origin == "null" or RE_LOOPBACK_ORIGIN.match(origin):
            return origin
        return None

    def _send_common_headers(self, content_type: str, content_len: int) -> None:
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(content_len))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        allowed_origin = self._cors_origin()
        if allowed_origin is not None:
            self.send_header("Access-Control-Allow-Origin", allowed_origin)
            self.send_header("Vary", "Origin")
            self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "Content-Type")

    def _send_json(self, status: int, data: Dict[str, Any]) -> None:
        raw = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self._send_common_headers("application/json; charset=utf-8", len(raw))
        self.end_headers()
        self.wfile.write(raw)

    def _maybe_refresh_snapshot(self, payload: Optional[Dict[str, Any]] = None) -> None:
        snap_out = self.server.snapshot_out
        if not snap_out:
            return
        try:
            export_snapshot(
                snap_out,
                brain_root=self.server.brain_root,
                fleets_registry=self.server.fleets_registry,
                query_rpc=self.server.query_rpc,
                pretty=True,
            )
        except OSError:
            pass

    def do_OPTIONS(self) -> None:
        self.send_response(204)
        self._send_common_headers("text/plain; charset=utf-8", 0)
        self.end_headers()

    def do_GET(self) -> None:
        parsed = urllib.parse.urlsplit(self.path)
        path = parsed.path.rstrip("/") or "/"
        qs = urllib.parse.parse_qs(parsed.query)

        if path == "/api/health":
            fleets = swarm_scanner.scan_fleets(
                brain_root=self.server.brain_root,
                fleets_registry=self.server.fleets_registry,
                query_rpc=False,
            )
            self._send_json(
                200,
                {
                    "ok": True,
                    "service": "superswarm-fleet-bridge",
                    "version": BRIDGE_VERSION,
                    "host": self.server.server_address[0],
                    "port": self.server.server_address[1],
                    "fleet_count": len(fleets),
                    "generated_at": _now_iso(),
                },
            )
            return

        if path == "/api/fleets":
            fleet_id = (qs.get("fleet_id") or [""])[0].strip() or None
            swarm_id = (qs.get("swarm_id") or [""])[0].strip() or None
            rpc_param = (qs.get("rpc") or [""])[0].strip().lower()
            query_rpc = self.server.query_rpc or rpc_param in ("1", "true", "yes")
            payload = build_snapshot_payload(
                brain_root=self.server.brain_root,
                fleets_registry=self.server.fleets_registry,
                fleet_id=fleet_id,
                swarm_id=swarm_id,
                source="live",
                query_rpc=query_rpc,
            )
            self._maybe_refresh_snapshot(payload)
            self._send_json(200, payload)
            return

        if path.startswith("/api/fleets/"):
            target_id = urllib.parse.unquote(path[len("/api/fleets/") :]).strip()
            fleets = swarm_scanner.scan_fleets(
                brain_root=self.server.brain_root,
                fleets_registry=self.server.fleets_registry,
                query_rpc=self.server.query_rpc,
            )
            found = next((f for f in fleets if f.get("fleet_id") == target_id), None)
            if found is None:
                self._send_json(404, {"ok": False, "error": f"Fleet not found: {target_id}"})
                return
            self._send_json(200, {"ok": True, "generated_at": _now_iso(), "fleet": found})
            return

        if path == "/api/asset":
            fleet_id = (qs.get("fleet_id") or [""])[0].strip()
            slice_id = (qs.get("slice") or [""])[0].strip()
            raw_idx = (qs.get("idx") or ["-1"])[0].strip()
            try:
                idx = int(raw_idx)
            except ValueError:
                self._send_json(400, {"ok": False, "error": "Invalid idx parameter"})
                return
            resolved = _resolve_whitelisted_asset(
                fleet_id=fleet_id,
                slice_id=slice_id,
                idx=idx,
                brain_root=self.server.brain_root,
                fleets_registry=self.server.fleets_registry,
            )
            if resolved is None:
                self._send_json(404, {"ok": False, "error": "Screenshot asset not found"})
                return
            asset_path, mime = resolved
            try:
                data = asset_path.read_bytes()
            except OSError:
                self._send_json(404, {"ok": False, "error": "Failed to read asset"})
                return
            self.send_response(200)
            self._send_common_headers(mime, len(data))
            self.end_headers()
            self.wfile.write(data)
            return

        self._send_json(404, {"ok": False, "error": f"Unknown endpoint: {path}"})

    def do_POST(self) -> None:
        parsed = urllib.parse.urlsplit(self.path)
        path = parsed.path.rstrip("/") or "/"
        if path != "/api/action":
            self._send_json(404, {"ok": False, "error": f"Unknown POST endpoint: {path}"})
            return

        raw_len = self.headers.get("Content-Length", "0")
        try:
            content_len = int(raw_len)
        except ValueError:
            self._send_json(400, {"ok": False, "error": "Invalid Content-Length"})
            return
        if content_len <= 0 or content_len > MAX_POST_BYTES:
            self._send_json(400, {"ok": False, "error": f"Request body size must be 1..{MAX_POST_BYTES} bytes"})
            return

        raw_body = self.rfile.read(content_len)
        try:
            body = json.loads(raw_body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            self._send_json(400, {"ok": False, "error": f"Invalid JSON: {exc}"})
            return
        if not isinstance(body, dict):
            self._send_json(400, {"ok": False, "error": "JSON body must be an object"})
            return

        result = mcp_server.execute_fleet_action(
            body,
            brain_root=self.server.brain_root,
            fleets_registry=self.server.fleets_registry,
        )
        if result.get("ok") and result.get("executed"):
            self._maybe_refresh_snapshot()
        self._send_json(200, result)


def create_bridge_server(
    host: str = DEFAULT_HOST,
    port: int = DEFAULT_PORT,
    brain_root: Optional[Path] = None,
    fleets_registry: Optional[Path] = None,
    snapshot_out: Optional[Path] = None,
    query_rpc: bool = False,
) -> FleetBridgeServer:
    safe_host = _validate_loopback_host(host)
    return FleetBridgeServer(
        (safe_host, int(port)),
        FleetBridgeHandler,
        brain_root=brain_root,
        fleets_registry=fleets_registry,
        snapshot_out=snapshot_out,
        query_rpc=query_rpc,
    )


def main(argv: Optional[list] = None) -> int:
    parser = argparse.ArgumentParser(
        description="SuperSwarm SSS v2 local fleet snapshot exporter and 127.0.0.1 HTTP bridge"
    )
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_exp = sub.add_parser("export-snapshot", help="Export fleet snapshot JSON atomically")
    p_exp.add_argument("--out", required=True, help="Output JSON file path")
    p_exp.add_argument("--brain-root", default=None, help="Override Antigravity brain root")
    p_exp.add_argument("--registry", default=None, help="Override fleets.json registry path")
    p_exp.add_argument("--rpc", action="store_true", help="Overlay live ConversationService annotations")
    p_exp.add_argument("--compact", action="store_true", help="Write compact JSON without indentation")

    p_srv = sub.add_parser("serve", help="Run localhost-only HTTP bridge (default 127.0.0.1:3868)")
    p_srv.add_argument("--host", default=DEFAULT_HOST, help="Bind host (127.0.0.1 only)")
    p_srv.add_argument("--port", type=int, default=DEFAULT_PORT, help="Bind port (default 3868)")
    p_srv.add_argument("--brain-root", default=None, help="Override Antigravity brain root")
    p_srv.add_argument("--registry", default=None, help="Override fleets.json registry path")
    p_srv.add_argument("--snapshot-out", default=None, help="Optional static snapshot JSON to auto-refresh")
    p_srv.add_argument("--rpc", action="store_true", help="Overlay live ConversationService annotations")

    args = parser.parse_args(argv)
    brain_root = Path(args.brain_root).expanduser() if args.brain_root else None
    registry = Path(args.registry).expanduser() if args.registry else None

    if args.cmd == "export-snapshot":
        payload = export_snapshot(
            Path(args.out),
            brain_root=brain_root,
            fleets_registry=registry,
            query_rpc=bool(args.rpc),
            pretty=not bool(args.compact),
        )
        print(
            json.dumps(
                {
                    "ok": True,
                    "out": str(Path(args.out).expanduser()),
                    "fleet_count": payload["fleet_count"],
                    "generated_at": payload["generated_at"],
                },
                ensure_ascii=False,
            )
        )
        return 0

    if args.cmd == "serve":
        snap_out = Path(args.snapshot_out).expanduser() if args.snapshot_out else None
        try:
            srv = create_bridge_server(
                host=args.host,
                port=args.port,
                brain_root=brain_root,
                fleets_registry=registry,
                snapshot_out=snap_out,
                query_rpc=bool(args.rpc),
            )
        except ValueError as exc:
            sys.stderr.write(f"ERROR: {exc}\n")
            return 2

        if snap_out:
            export_snapshot(
                snap_out,
                brain_root=brain_root,
                fleets_registry=registry,
                query_rpc=bool(args.rpc),
                pretty=True,
            )
        bind_host, bind_port = srv.server_address
        sys.stderr.write(
            f"[fleet-bridge] listening on http://{bind_host}:{bind_port} "
            f"(loopback-only, snapshot_out={snap_out or 'none'})\n"
        )
        sys.stderr.flush()
        try:
            srv.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            srv.server_close()
        return 0

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
