from __future__ import annotations

import argparse

from werkzeug.serving import make_server

from middleware.app import create_app


def main() -> None:
    parser = argparse.ArgumentParser(prog="middleware")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8080)
    parser.add_argument("--upstream", required=True)
    parser.add_argument("--delay-request-ms", type=int, default=0)
    parser.add_argument("--delay-response-ms", type=int, default=0)
    parser.add_argument("--upstream-timeout-s", type=float, default=30.0)
    args = parser.parse_args()

    app = create_app(
        upstream_base_url=args.upstream,
        delay_request_ms=args.delay_request_ms,
        delay_response_ms=args.delay_response_ms,
        upstream_timeout_s=args.upstream_timeout_s,
    )
    server = make_server(args.host, args.port, app, threaded=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
