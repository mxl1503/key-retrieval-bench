#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).parents[2] / "src"))

from orchestrator.config import ExperimentConfig
from orchestrator.results import write_results
from orchestrator.runner import run_experiment


def _server_args(profile: str) -> list[str]:
    if profile == "unlimited":
        # Keep this effectively "high capacity" while preventing FD exhaustion.
        return ["--max-workers", "256"]
    if profile == "single_400":
        return ["--max-workers", "1", "--request-delay-ms", "2"]
    if profile == "three_1200":
        return ["--max-workers", "3", "--request-delay-ms", "2"]
    if profile == "single_rsa25":
        return ["--max-workers", "1", "--request-delay-ms", "40"]
    raise ValueError(f"Unknown server profile: {profile}")


def _wait_for_health(host: str, port: int, timeout_s: float = 20.0) -> bool:
    deadline = time.monotonic() + timeout_s
    url = f"http://{host}:{port}/health"
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=1.0) as response:
                if response.status == 200:
                    return True
        except (urllib.error.URLError, TimeoutError):
            time.sleep(0.3)
    return False


def _start_server(profile: str, host: str, port: int) -> subprocess.Popen:
    cmd = [sys.executable, "-m", "server", "--host", host, "--port", str(port)]
    cmd.extend(_server_args(profile))
    env = dict(**os.environ)
    src_path = str(Path(__file__).parents[2] / "src")
    env["PYTHONPATH"] = src_path + (
        f":{env['PYTHONPATH']}" if env.get("PYTHONPATH") else ""
    )
    proc = subprocess.Popen(cmd, env=env)
    if not _wait_for_health(host, port):
        _stop_server(proc)
        raise RuntimeError(
            f"Server failed health check on {host}:{port} for profile={profile}"
        )
    return proc


def _stop_server(proc: subprocess.Popen) -> None:
    proc.terminate()
    try:
        proc.wait(timeout=5.0)
    except subprocess.TimeoutExpired:
        proc.kill()


def _server_profile_for_key(key: str) -> str:
    """Resolve actual runtime server profile from config key tokens."""
    if "__unlimited__" in key:
        return "unlimited"
    if "__single_400__" in key:
        return "single_400"
    if "__three_1200__" in key:
        return "three_1200"
    if "__single_rsa25__" in key:
        return "single_rsa25"
    return "single_400"


def _profile_for_key(chart: str, key: str) -> str:
    """Resolve output bucket/profile label per chart.

    - chart2: grouped by algorithm token (aes-256-xts / aes-256-gcm)
    - chart3: same as chart1 profile grouping
    - chart4/5/6: grouped into a single chart-named bucket
    - chart1/default: grouped by profile token
    """
    if chart == "chart2":
        if "__aes-256-xts__" in key:
            return "aes-256-xts"
        if "__aes-256-gcm__" in key:
            return "aes-256-gcm"
        return "chart2"
    if chart == "chart3":
        return _server_profile_for_key(key)
    if chart in {"chart4", "chart5", "chart6"}:
        return chart
    return _server_profile_for_key(key)


def _run_one(
    key: str,
    cfg: dict,
    chart: str,
    profile: str,
    results_root: str,
    host: str,
    port: int,
    max_client_workers: int,
) -> tuple[bool, str | None]:
    out_dir = Path(results_root) / chart / profile
    cfg = dict(cfg)
    cfg["output_dir"] = str(out_dir)
    cfg["server_url"] = f"http://{host}:{port}"
    cfg["num_workers"] = min(
        int(cfg.get("num_workers", max_client_workers)),
        max_client_workers,
        int(cfg.get("num_files", max_client_workers)),
    )
    exp = ExperimentConfig(**cfg)
    try:
        result = run_experiment(exp)
        write_results(result)
        ok = sum(1 for r in result.records if r.success)
        print(f"ok  {key}  ({ok}/{exp.num_files})")
        return True, None
    except Exception as e:
        print(f"FAILED {key}: {e}")
        return False, str(e)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--chart", required=True, choices=[f"chart{i}" for i in range(1, 7)]
    )
    parser.add_argument(
        "--config",
        default="experiments/chart_spec/configs",
        help="Directory containing chartX.yaml files",
    )
    parser.add_argument(
        "--limit", type=int, default=0, help="Run first N configs only (0=all)"
    )
    parser.add_argument(
        "--host", default="127.0.0.1", help="Server host to bind and target"
    )
    parser.add_argument(
        "--port", type=int, default=8000, help="Server port to bind and target"
    )
    parser.add_argument(
        "--results-root",
        default="experiments/chart_spec/results",
        help="Base directory for measured outputs",
    )
    parser.add_argument(
        "--max-client-workers",
        type=int,
        default=64,
        help="Cap client-side worker threads per run (prevents FD exhaustion)",
    )
    args = parser.parse_args()

    chart_root = Path(args.results_root) / args.chart
    if chart_root.exists():
        shutil.rmtree(chart_root)
    chart_root.mkdir(parents=True, exist_ok=True)

    cfg_path = Path(args.config) / f"{args.chart}.yaml"
    raw = yaml.safe_load(cfg_path.read_text())
    items = sorted(raw.items())
    if args.limit > 0:
        items = items[: args.limit]

    failed = 0
    failed_runs: list[dict[str, str]] = []
    current_profile = None
    server_proc: subprocess.Popen | None = None
    try:
        for i, (key, cfg) in enumerate(items, start=1):
            profile = _profile_for_key(args.chart, key)
            server_profile = _server_profile_for_key(key)
            if server_profile != current_profile:
                if server_proc is not None:
                    _stop_server(server_proc)
                print(f"\n=== starting server profile: {server_profile} ===")
                server_proc = _start_server(server_profile, args.host, args.port)
                current_profile = server_profile
            print(f"[{i}/{len(items)}]", end=" ")
            ok, err = _run_one(
                key,
                cfg,
                args.chart,
                profile,
                args.results_root,
                args.host,
                args.port,
                args.max_client_workers,
            )
            final_error = err
            if (
                not ok
                and err is not None
                and (
                    "Health check failed" in err
                    or "Request timed out" in err
                    or "Read timed out" in err
                )
            ):
                print(" -> restarting server and retrying once")
                if server_proc is not None:
                    _stop_server(server_proc)
                server_proc = _start_server(server_profile, args.host, args.port)
                ok, _ = _run_one(
                    key,
                    cfg,
                    args.chart,
                    profile,
                    args.results_root,
                    args.host,
                    args.port,
                    args.max_client_workers,
                )
                if not ok:
                    # Keep the original timeout-ish reason plus retry marker.
                    final_error = f"{err} | retry_failed"
                else:
                    final_error = None
            if not ok:
                failed += 1
                failed_runs.append(
                    {
                        "key": key,
                        "profile": profile,
                        "error": final_error or "unknown",
                    }
                )
    finally:
        if server_proc is not None:
            _stop_server(server_proc)

    print(f"\nDone: {len(items) - failed}/{len(items)} successful")
    if failed_runs:
        fail_dir = Path(args.results_root) / args.chart
        fail_dir.mkdir(parents=True, exist_ok=True)
        ts = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
        fail_path = fail_dir / f"failed_{args.chart}_{ts}.json"
        fail_path.write_text(json.dumps(failed_runs, indent=2))
        print(f"Failed run list written to: {fail_path}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
