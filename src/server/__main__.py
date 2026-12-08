from __future__ import annotations

import argparse
from dataclasses import replace

from server.app import create_app
from server.config import load_settings


def main() -> None:
    parser = argparse.ArgumentParser(prog="server")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--debug", action="store_true")
    parser.add_argument("--max-workers", type=int, default=None)
    parser.add_argument("--request-delay-ms", type=int, default=None)
    args = parser.parse_args()

    settings = load_settings()
    if args.max_workers is not None:
        settings = replace(settings, max_workers=args.max_workers)
    if args.request_delay_ms is not None:
        settings = replace(settings, request_delay_ms=args.request_delay_ms)

    app = create_app(settings)
    app.run(host=args.host, port=args.port, debug=args.debug, threaded=True)


if __name__ == "__main__":
    main()
