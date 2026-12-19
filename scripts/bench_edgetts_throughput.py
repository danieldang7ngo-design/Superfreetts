#!/usr/bin/env python3
"""Throughput bench for the vendored EdgeTTS client.

Calls ``external/edge_tts`` exactly the way the add-on does (Communicate ->
``stream()``, count audio bytes, same default rate/pitch/volume), so the numbers
transfer to a real batch.  Nothing here touches the add-on's cooldown, retry
budget or semaphore: this measures the raw client at a given concurrency.

Known difference from the service: the bench calls ``pacer.reserve()`` *after*
taking the arm semaphore, while ``service_edgetts`` reserves *before* the
request permit (a pace sleep under a permit would shrink the cap to 1).  Bench
pacer waits are therefore an upper bound, not the service's exact schedule.

Usage:
    python scripts/bench_edgetts_throughput.py --requests 20 --workers 3
    python scripts/bench_edgetts_throughput.py --arms 3,6,12 --requests 300 \\
        --out /tmp/bench_edgetts.json
    python scripts/bench_edgetts_throughput.py --self-test

Flags:
    --requests N     measured requests per arm (default 20)
    --workers W      concurrency for the single-arm run (default 3)
    --arms 3,6,12    run the same load at several concurrencies, 60 s apart
    --voice NAME     EdgeTTS voice key (default vi-VN-HoaiMyNeural)
    --out PATH       write the full report as JSON
    --self-test      12-request smoke run (4 sequential + 8 at cap 3); proves
                     the harness and prints per-request rows.  It cannot
                     prove the pacing gate: it only checks request counts,
                     concurrency and timings, so it passes even when every
                     response is a 429
    --seed N         fixed seed for the Vietnamese text corpus (default 1337)
    --gap S          seconds between arms (default 60)
    --timeout S      per-request wall clock cap (default 60)
    --warmup N       unmeasured requests before each arm (default 0)
    --pacer off|on   use the add-on's adaptive pacer (default off)
    --retry-429 N    retry a 429 up to N times per text with the service's
                     own backoff (default 0: a 429 costs nothing, which is
                     not what production pays)

Exit status: 0 when the run completed (failures are reported, not raised).
--self-test exits non-zero if the harness itself misbehaved.
"""

import argparse
import asyncio
import importlib.util
import json
import math
import os
import random
import sys
import time
from typing import Any, Dict, List, Optional, Tuple

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXTERNAL_DIR = os.path.join(REPO_ROOT, "external")
sys.path.insert(0, EXTERNAL_DIR)

import edge_tts  # noqa: E402  (vendored package; path must come first)


def _load_pacer_module():
    """Load ``superfreetts_addon/audio/edgetts_pacer.py`` by path.

    ``from superfreetts_addon.audio.edgetts_pacer import ...`` fails outside Anki:
    ``superfreetts_addon/__init__.py`` imports ``anki``/``aqt`` when it is
    not running under pytest.  The pacer is stdlib-only so it loads alone.
    """
    spec = importlib.util.spec_from_file_location(
        "edgetts_pacer",
        os.path.join(REPO_ROOT, "superfreetts_addon", "audio", "edgetts_pacer.py"),
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


edgetts_pacer = _load_pacer_module()

DEFAULT_VOICE = "vi-VN-HoaiMyNeural"
DEFAULT_TIMEOUT = 60.0

# Deterministic Vietnamese corpus: short sentences, accents, digits and a comma
# so the SSML path exercises multi-segment text like a real card does.
_WORDS = [
    "học sinh", "giáo viên", "bài học", "ngôn ngữ", "máy tính", "thời tiết",
    "gia đình", "thành phố", "nông thôn", "kinh nghiệm", "câu hỏi", "câu trả lời",
    "phát triển", "kỹ thuật", "âm thanh", "bản dịch", "từ vựng", "ngữ pháp",
    "buổi sáng", "buổi chiều", "cuối tuần", "mùa hè", "hà nội", "đà nẵng",
]
_TAILS = [
    "hôm nay trời đẹp và mát mẻ.",
    "tôi đang đọc một cuốn sách mới.",
    "bạn có thể giải thích lại không?",
    "chúng tôi sẽ gặp nhau lúc 8 giờ.",
    "đây là một ví dụ rất đơn giản.",
    "anh ấy đã hoàn thành bài tập về nhà.",
]


def build_texts(count: int, seed: int) -> List[str]:
    """Deterministic corpus: same seed -> same texts, independent of run order."""
    rng = random.Random(seed)
    texts = []
    for _ in range(count):
        words = rng.sample(_WORDS, 3)
        texts.append("{} {} {}".format(words[0], words[1], words[2]).capitalize()
                     + ", " + rng.choice(_TAILS))
    return texts


def percentile(values: List[float], pct: float) -> Optional[float]:
    """Nearest-rank percentile (no interpolation), matches edgetts_metrics."""
    if not values:
        return None
    ordered = sorted(values)
    rank = int(math.ceil((pct / 100.0) * len(ordered))) - 1
    if rank < 0:
        rank = 0
    if rank >= len(ordered):
        rank = len(ordered) - 1
    return ordered[rank]


def _close_code(exc: BaseException) -> Optional[int]:
    code = getattr(exc, "code", None)
    if isinstance(code, int) and 1000 <= code <= 4999:
        return code
    # Only a WebSocket exception's text can carry a close code; a truncation
    # message embeds a byte count ("1024 bytes before close").
    name = type(exc).__name__
    if "WebSocket" not in name and not name.startswith("WS"):
        return None
    text = str(exc)
    for token in ("1000", "1001", "1002", "1006", "1011", "1012", "1013"):
        if token in text:
            return int(token)
    return None


def classify(exc: BaseException) -> Tuple[str, Optional[int]]:
    """Map an exception to the same buckets edgetts_metrics uses."""
    name = type(exc).__name__
    message = str(exc)
    status = getattr(exc, "status", None)
    lowered = message.lower()

    if isinstance(exc, asyncio.TimeoutError) or name in ("TimeoutError",):
        return "timeout", None
    if status in (429, 503):
        return "rate_limited", None
    if any(marker in lowered for marker in ("429", "too many requests", "rate limit")):
        return "rate_limited", None
    # Only 401/403 are auth.  A WSServerHandshakeError with status 500 is a
    # server failure, not a credential problem.
    if status in (401, 403):
        return "auth_403", None
    # The vendored truncation guard raises NoAudioReceived, so this branch must
    # come BEFORE the generic no-audio branch or it is unreachable.
    if "IncompleteAudio" in name or "turn never ended" in lowered or "turn.end" in lowered:
        audio_bytes = getattr(exc, "audio_bytes", 0) or 0
        bucket = "incomplete_audio" if audio_bytes else "closed_before_audio"
        return bucket, _close_code(exc)
    if "NoAudioReceived" in name or "no audio" in lowered:
        return "no_audio", None
    if isinstance(exc, edge_tts.exceptions.WebSocketError):
        return "closed_before_audio", _close_code(exc)
    if isinstance(exc, OSError):
        return "connectivity", None
    return "other", _close_code(exc)


async def _one_request(text: str, voice: str, timeout: float,
                       pacer=None) -> Dict[str, Any]:
    record = {
        "ms": None,
        "bucket": "other",
        "error": None,
        "close_code": None,
        "bytes": 0,
        "chars": len(text),
    }
    started = time.perf_counter()
    try:
        if pacer is not None:
            delay = pacer.reserve()
            if delay > 0:
                await asyncio.sleep(delay)
        communicate = edge_tts.Communicate(text, voice, rate="+0%", pitch="+0Hz", volume="+0%")

        async def _collect() -> int:
            total = 0
            async for chunk in communicate.stream():
                if chunk["type"] == "audio":
                    total += len(chunk["data"])
            return total

        total = await asyncio.wait_for(_collect(), timeout=timeout)
        record["bytes"] = total
        if total <= 0:
            record["bucket"] = "no_audio"
            record["error"] = "empty audio stream"
        else:
            record["bucket"] = "ok"
    except BaseException as exc:  # noqa: BLE001 - the bench must classify everything
        if isinstance(exc, (KeyboardInterrupt, SystemExit)):
            raise
        bucket, code = classify(exc)
        record["bucket"] = bucket
        record["close_code"] = code
        record["error"] = "{}: {}".format(type(exc).__name__, exc)
    finally:
        record["ms"] = round((time.perf_counter() - started) * 1000.0, 1)
    if pacer is not None:
        pacer.note(record["bucket"])
    return record


async def _request_with_retries(text: str, voice: str, timeout: float,
                                pacer=None, retry_429: int = 0) -> Dict[str, Any]:
    """One measured text, retrying a 429 the way the service does.

    Without this a 429 costs the bench ~150 ms while production pays 5-15 s
    of backoff, which made a throttled arm look like the fastest one.
    """
    attempt = 0
    limited = 0
    while True:
        record = await _one_request(text, voice, timeout, pacer=pacer)
        record["attempts"] = attempt + 1
        if record["bucket"] == "rate_limited":
            limited += 1
        if record["bucket"] != "rate_limited" or attempt >= retry_429:
            # A retry hides the 429 from ``buckets``; the gate needs the
            # number the server actually sent, so carry it on the row.
            record["rate_limited"] = limited
            return record
        delay = min(15.0, (attempt + 1) * 5.0 * random.uniform(0.75, 1.25))
        attempt += 1
        await asyncio.sleep(delay)


async def run_arm(texts: List[str], workers: int, voice: str, timeout: float,
                  warmup: int, pacer=None, retry_429: int = 0) -> Dict[str, Any]:
    """Run one arm, return per-request rows plus the aggregate.

    ``texts[:warmup]`` only warm the connection; they are not measured, so the
    reported ``requests`` is the measured sample (``--requests``), not the
    warmup + sample.
    """
    measured_texts = texts[warmup:] if warmup > 0 else texts
    if warmup > 0:
        semaphore_warmup = asyncio.Semaphore(workers)
        await asyncio.gather(*[
            _guarded(semaphore_warmup, text, voice, timeout, pacer)
            for text in texts[:warmup]
        ])

    pacer_before = pacer.snapshot() if pacer is not None else {}
    semaphore = asyncio.Semaphore(max(1, workers))
    inflight = 0
    peak = 0
    lock = asyncio.Lock()

    async def _task(text: str, index: int) -> Dict[str, Any]:
        nonlocal inflight, peak
        async with semaphore:
            async with lock:
                inflight += 1
                peak = max(peak, inflight)
            try:
                record = await _request_with_retries(
                    text, voice, timeout, pacer=pacer, retry_429=retry_429
                )
            finally:
                async with lock:
                    inflight -= 1
        record["index"] = index
        return record

    started = time.perf_counter()
    rows = await asyncio.gather(*[_task(text, i) for i, text in enumerate(measured_texts)])
    wall = time.perf_counter() - started

    ok = [row["ms"] for row in rows if row["bucket"] == "ok"]
    buckets: Dict[str, int] = {}
    for row in rows:
        buckets[row["bucket"]] = buckets.get(row["bucket"], 0) + 1
    all_ms = [row["ms"] for row in rows]
    pacer_after = pacer.snapshot() if pacer is not None else {}
    return {
        "workers": workers,
        "requests": len(rows),
        "attempts": sum(row.get("attempts", 1) for row in rows),
        "wall_s": round(wall, 2),
        "wall_with_retries": round(wall, 2),
        "req_per_s": round(len(rows) / wall, 3) if wall > 0 else None,
        "ok": len(ok),
        "buckets": buckets,
        "rate_limited": sum(row.get("rate_limited", 0) for row in rows),
        "rate_limited_final": buckets.get("rate_limited", 0),
        "pacer_429": (pacer_after.get("rate_limited", 0)
                      - pacer_before.get("rate_limited", 0)
                      if pacer is not None else 0),
        "pacer_waits": (pacer_after.get("waits", 0) - pacer_before.get("waits", 0)
                        if pacer is not None else 0),
        "pacer_wait_s": (round(pacer_after.get("wait_s", 0.0)
                              - pacer_before.get("wait_s", 0.0), 3)
                         if pacer is not None else 0.0),
        "pacer_rate": pacer_after.get("rate") if pacer is not None else None,
        "p50_ms": percentile(ok, 50),
        "p95_ms": percentile(ok, 95),
        "max_ms": max(all_ms) if all_ms else None,
        "max_concurrency": peak,
        "rows": rows,
    }


async def _guarded(semaphore: asyncio.Semaphore, text: str, voice: str,
                   timeout: float, pacer=None) -> Dict[str, Any]:
    async with semaphore:
        return await _one_request(text, voice, timeout, pacer=pacer)


def print_arm(arm: Dict[str, Any], show_rows: bool) -> None:
    print("")
    print("arm workers={workers} requests={requests} wall={wall_s}s "
          "req/s={req_per_s}".format(**arm))
    print("  ok={ok} p50={p50_ms}ms p95={p95_ms}ms max={max_ms}ms "
          "max_concurrency={max_concurrency}".format(**arm))
    attempts = arm.get("attempts", arm.get("requests"))
    limited = arm.get("rate_limited", 0)
    print("  attempts={0} wall_with_retries={1}s 429={2} ({3:.1f}%)"
          .format(attempts, arm.get("wall_with_retries", arm["wall_s"]), limited,
                  100.0 * limited / attempts if attempts else 0.0))
    if "pacer_waits" in arm:
        print("  pacer: waits={0} wait={1}s rate={2}"
              .format(arm["pacer_waits"], arm["pacer_wait_s"], arm["pacer_rate"]))
    print("  buckets: " + ", ".join(
        "{}={}".format(key, value) for key, value in sorted(arm["buckets"].items())))
    if show_rows:
        for row in arm["rows"]:
            extra = ""
            if row["close_code"] is not None:
                extra += " close={}".format(row["close_code"])
            if row["error"]:
                extra += " {}".format(row["error"][:140])
            print("    #{index:03d} {ms:>8}ms {bucket:<18} {bytes:>7}B{extra}".format(
                extra=extra, **row))


async def _main_async(args: argparse.Namespace) -> int:
    if args.self_test:
        return await _self_test(args)

    arms = [int(part) for part in args.arms.split(",")] if args.arms else [args.workers]
    total = max(arms) * (args.requests + args.warmup)
    texts = build_texts(total, args.seed)
    cursor = 0

    report = {
        "meta": {
            "edge_tts_version": getattr(edge_tts, "__version__", "unknown"),
            "edge_tts_path": os.path.dirname(os.path.abspath(edge_tts.__file__)),
            "voice": args.voice,
            "requests": args.requests,
            "seed": args.seed,
            "timeout_s": args.timeout,
            "pacer": args.pacer,
            "retry_429": args.retry_429,
            "started": time.strftime("%Y-%m-%d %H:%M:%S"),
        },
        "arms": [],
    }

    for arm_index, workers in enumerate(arms):
        if arm_index > 0 and args.gap > 0:
            print("sleeping {}s between arms ...".format(args.gap))
            await asyncio.sleep(args.gap)
        arm_texts = texts[cursor:cursor + args.requests + args.warmup]
        cursor += len(arm_texts)
        pacer = None
        if args.pacer == "on":
            pacer = edgetts_pacer.pacer
            pacer.reset(unique_tasks=len(arm_texts), burst=float(workers))
        arm = await run_arm(arm_texts, workers, args.voice, args.timeout, args.warmup,
                            pacer=pacer, retry_429=args.retry_429)
        print_arm(arm, show_rows=False)
        report["arms"].append(arm)

    if args.out:
        with open(args.out, "w", encoding="utf-8") as handle:
            json.dump(report, handle, ensure_ascii=False, indent=2)
        print("")
        print("wrote {}".format(args.out))
    return 0


async def _self_test(args: argparse.Namespace) -> int:
    """12 requests: 4 sequential, then 8 at cap 3. Prints every row."""
    print("self-test: edge_tts {version} at {path}".format(
        version=getattr(edge_tts, "__version__", "unknown"),
        path=os.path.dirname(os.path.abspath(edge_tts.__file__))))
    texts = build_texts(16, args.seed)

    sequential = await run_arm(texts[:4], 1, args.voice, args.timeout, 0)
    concurrent = await run_arm(texts[4:12], 3, args.voice, args.timeout, 0)
    print_arm(sequential, show_rows=True)
    print_arm(concurrent, show_rows=True)

    problems = []
    if sequential["requests"] != 4 or concurrent["requests"] != 8:
        problems.append("request count mismatch")
    for arm in (sequential, concurrent):
        if arm["max_concurrency"] > arm["workers"]:
            problems.append("concurrency exceeded the semaphore")
        for row in arm["rows"]:
            if row["ms"] is None or row["ms"] < 0:
                problems.append("missing timing for request {}".format(row.get("index")))
    if problems:
        print("")
        print("SELF-TEST FAIL: " + "; ".join(sorted(set(problems))))
        return 1
    print("")
    print("SELF-TEST PASS: 12 requests measured, harness accounting consistent")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--requests", type=int, default=20)
    parser.add_argument("--workers", type=int, default=3)
    parser.add_argument("--arms", default="")
    parser.add_argument("--voice", default=DEFAULT_VOICE)
    parser.add_argument("--out", default="")
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--seed", type=int, default=1337)
    parser.add_argument("--gap", type=float, default=60.0)
    parser.add_argument("--timeout", type=float, default=DEFAULT_TIMEOUT)
    parser.add_argument("--warmup", type=int, default=0)
    parser.add_argument("--pacer", choices=("off", "on"), default="off")
    parser.add_argument("--retry-429", dest="retry_429", type=int, default=0)
    return parser


def main() -> int:
    args = build_parser().parse_args()
    if args.requests < 1:
        print("--requests must be >= 1")
        return 2
    if args.workers < 1:
        print("--workers must be >= 1")
        return 2
    return asyncio.run(_main_async(args))


if __name__ == "__main__":
    sys.exit(main())
