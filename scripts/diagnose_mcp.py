"""Repeat real local MCP probes and retain per-request stability evidence."""

import argparse
import concurrent.futures
import datetime
import json
import os
from pathlib import Path
import re
import statistics
import time
import urllib.request


def validate(value):
    expected = {
        "search_sources", "commit_history", "trace_target",
        "travel_places", "travel_weather", "travel_lodging",
    }
    if not value.get("protocol") or set(value.get("tools", [])) != expected:
        raise ValueError("Protocol or tool discovery is incomplete")
    if "strata://workspace" not in value.get("resources", []):
        raise ValueError("Workspace resource is missing")
    if "research" not in value.get("prompts", []):
        raise ValueError("Research prompt is missing")
    for row in value.get("result", []):
        if row.get("source", "").startswith("git:"):
            history = json.loads(row["body"])
            if isinstance(history, list) and history and all(
                isinstance(item, dict) and re.fullmatch(r"[0-9a-f]{40}", item.get("sha", ""))
                for item in history
            ):
                return
    raise ValueError("commit_history did not return Git commit evidence")


def children(state):
    if state is None:
        return None
    found = []
    for proc in Path("/proc").glob("[0-9]*"):
        try:
            args = (proc / "cmdline").read_bytes().split(b"\0")
            if b"strata.studio.mcp_server" in args and b"--state" in args:
                if args[args.index(b"--state") + 1] == os.fsencode(state):
                    found.append(int(proc.name))
        except (OSError, IndexError):
            continue
    return sorted(found)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", required=True)
    parser.add_argument("--serial", type=int, default=30)
    parser.add_argument("--concurrent", type=int, default=30)
    parser.add_argument("--workers", type=int, default=3)
    parser.add_argument("--timeout", type=float, default=30)
    parser.add_argument("--state", type=Path, help="Exact MCP state directory; Linux only")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if min(args.serial, args.concurrent) < 0 or min(args.workers, args.timeout) <= 0:
        parser.error("Counts must be nonnegative and workers/timeout positive")
    if args.serial + args.concurrent == 0:
        parser.error("At least one real probe is required")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    state = args.state.resolve() if args.state else None
    if state is not None and not state.is_dir():
        parser.error("--state must identify the existing MCP database directory")
    before = children(state)
    results = []

    def request(phase, sample):
        row = {
            "phase": phase, "sample": sample,
            "started": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        }
        start = time.perf_counter()
        try:
            opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
            req = urllib.request.Request(
                args.base.rstrip("/") + "/studio/api/mcp-probe",
                data=b"{}", headers={"Content-Type": "application/json"},
            )
            with opener.open(req, timeout=args.timeout) as response:
                row["status"] = response.status
                value = json.load(response)
            validate(value)
            row["ok"] = True
        except Exception as error:
            row.update(ok=False, error=type(error).__name__ + ": " + str(error))
        row["seconds"] = round(time.perf_counter() - start, 4)
        return row

    with args.output.open("w", encoding="utf-8") as receipt:
        def record(row):
            results.append(row)
            receipt.write(json.dumps(row) + "\n")
            receipt.flush()
            print(json.dumps(row), flush=True)

        for index in range(args.serial):
            record(request("serial", index + 1))
        with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as pool:
            pending = [pool.submit(request, "concurrent", i + 1) for i in range(args.concurrent)]
            for future in concurrent.futures.as_completed(pending):
                record(future.result())

    after = children(state)
    for _ in range(10):
        if not after:
            break
        time.sleep(0.2)
        after = children(state)
    summary = {
        "base": args.base, "timeout_seconds": args.timeout,
        "state": str(state) if state else None,
        "concurrency": args.workers, "load_average": os.getloadavg() if hasattr(os, "getloadavg") else None,
        "cpus": os.cpu_count(), "children_before": before, "children_after": after,
        "requests": len(results), "failures": sum(not row["ok"] for row in results),
    }
    for phase in ("serial", "concurrent"):
        times = [row["seconds"] for row in results if row["phase"] == phase]
        if times:
            summary[phase] = {"count": len(times), "min": min(times), "median": statistics.median(times), "max": max(times)}
    args.output.with_suffix(".summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary), flush=True)
    return 1 if summary["failures"] or after else 0


if __name__ == "__main__":
    raise SystemExit(main())
