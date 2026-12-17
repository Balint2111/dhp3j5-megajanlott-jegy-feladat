from math import isfinite, isqrt
from socket import gethostname
from time import monotonic

from flask import Flask, jsonify, request

app = Flask(__name__)


@app.get("/health")
def health():
    return jsonify(status="ok")


@app.get("/api/message")
def message():
    return jsonify(
        message="Hello from Python 2.0!",
        application="Kubernetes homework",
    )


@app.get("/api/info")
def info():
    return jsonify(hostname=gethostname(), version="2.0")


def is_prime(number):
    return all(
        number % divisor != 0
        for divisor in range(2, isqrt(number) + 1)
    )


@app.get("/api/compute")
def compute():
    try:
        seconds = float(request.args.get("seconds", "2"))
    except ValueError:
        return jsonify(error="seconds must be a number"), 400

    if not isfinite(seconds) or seconds <= 0:
        return jsonify(error="seconds must be finite and positive"), 400

    started = monotonic()
    deadline = started + min(seconds, 15)
    candidate = 2
    prime_count = 0

    while monotonic() < deadline:
        if is_prime(candidate):
            prime_count += 1
        candidate += 1

    return jsonify(
        hostname=gethostname(),
        execution_time=round(monotonic() - started, 3),
        calculation="prime numbers",
        result=prime_count,
    )
