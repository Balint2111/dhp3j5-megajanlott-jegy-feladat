import logging
import os
import signal
import sys
from concurrent.futures import ThreadPoolExecutor
from threading import Event

import requests


def send_compute_request(url, duration):
    try:
        response = requests.get(url, params={"seconds": duration}, timeout=(3, 25))
        response.raise_for_status()
        logging.info("HTTP %s %s", response.status_code, response.text.strip())
    except requests.RequestException as error:
        logging.warning("Compute request failed: %s", error)


def run_load_generator():
    backend_url = os.environ["BACKEND_URL"].rstrip("/")
    interval = float(os.environ["REQUEST_INTERVAL"])
    duration = os.environ["COMPUTE_DURATION"]
    concurrency = int(os.environ["CONCURRENT_REQUESTS"])

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    logging.info(
        "Backend=%s interval=%ss duration=%ss concurrency=%s",
        backend_url,
        interval,
        duration,
        concurrency,
    )

    stop = Event()
    signal.signal(signal.SIGINT, lambda *_: stop.set())
    signal.signal(signal.SIGTERM, lambda *_: stop.set())

    url = f"{backend_url}/api/compute"
    with ThreadPoolExecutor(max_workers=concurrency) as executor:
        while not stop.is_set():
            batch = [
                executor.submit(send_compute_request, url, duration)
                for _ in range(concurrency)
            ]
            for request in batch:
                request.result()
            stop.wait(interval)


def main():
    mode = os.environ.get("APP_MODE", "server")
    if mode == "load-generator":
        run_load_generator()
        return
    if mode != "server":
        raise SystemExit(f"Unknown APP_MODE: {mode}")

    bind = os.environ.get("APP_BIND", "0.0.0.0:5000")
    os.execv(
        sys.executable,
        [
            sys.executable, "-m", "gunicorn",
            "--bind", bind,
            "--workers", "2",
            "--threads", "4",
            "app:app",
        ],
    )


if __name__ == "__main__":
    main()
