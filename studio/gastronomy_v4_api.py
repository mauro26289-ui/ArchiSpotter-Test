"""Paid-request wrapper for V4.

gastronomy_v3.request already waits and retries on 429. This wrapper adds retries for
server and connection errors, and turns a bare HTTP error into a readable message.
A timeout is never retried: that call may already have been billed.
"""
import json
import os
import time
import urllib.error

import gastronomy_v3

RETRY_CODES = {500, 502, 503, 504}
ATTEMPTS = 3


def redact(value, limit=500):
    value = str(value or "")
    key = os.environ.get("OPENAI_API_KEY", "")
    return (value.replace(key, "[redacted]") if key else value)[:limit]


def model():
    return os.environ.get("OPENAI_MODEL") or "gpt-4.1-mini"


def paid_request(payload, sleep=time.sleep, send=None):
    send = send or gastronomy_v3.request
    for attempt in range(ATTEMPTS):
        try:
            return send(payload)
        except urllib.error.HTTPError as exc:
            if exc.code in RETRY_CODES and attempt < ATTEMPTS - 1:
                sleep(5 * 2 ** attempt)
                continue
            detail = ""
            try:
                detail = json.loads(exc.read()).get("error", {}).get("message", "")
            except (ValueError, AttributeError, TypeError, OSError):
                pass
            raise RuntimeError(f"OpenAI HTTP {exc.code}: {redact(detail)}") from None
        except urllib.error.URLError as exc:
            if attempt < ATTEMPTS - 1:
                sleep(5 * 2 ** attempt)
                continue
            raise RuntimeError(f"OpenAI network error: {type(exc.reason).__name__}") from None
