"""V4 requests default to one HTTP attempt; explicit injected transports may test retries."""
import json
import os
import time
import urllib.error

import urllib.request

def request_once(payload):
    req = urllib.request.Request('https://api.openai.com/v1/responses', data=json.dumps(payload).encode(), headers={'Authorization':'Bearer '+os.environ['OPENAI_API_KEY'], 'Content-Type':'application/json'})
    with urllib.request.urlopen(req, timeout=180) as response:
        return json.load(response)

RETRY_CODES = {500, 502, 503, 504}
ATTEMPTS = 3


def redact(value, limit=500):
    value = str(value or "")
    key = os.environ.get("OPENAI_API_KEY", "")
    return (value.replace(key, "[redacted]") if key else value)[:limit]


def model():
    return os.environ.get("OPENAI_MODEL") or "gpt-4.1-mini"


def paid_request(payload, sleep=time.sleep, send=None, max_attempts=None):
    send = send or request_once
    # Never infer permission to retry from an injected transport. The caller must
    # opt in explicitly; production requests remain single-attempt by default.
    attempts = 1 if max_attempts is None else max_attempts
    if type(attempts) is not int or attempts < 1:
        raise ValueError("Attempt budget must be a positive integer")
    for attempt in range(attempts):
        try:
            return send(payload)
        except urllib.error.HTTPError as exc:
            if exc.code in RETRY_CODES and attempt < attempts - 1:
                sleep(5 * 2 ** attempt)
                continue
            detail = ""
            try:
                detail = json.loads(exc.read()).get("error", {}).get("message", "")
            except (ValueError, AttributeError, TypeError, OSError):
                pass
            raise RuntimeError(f"OpenAI HTTP {exc.code}: {redact(detail)}") from None
        except urllib.error.URLError as exc:
            if not isinstance(exc.reason, TimeoutError) and attempt < attempts - 1:
                sleep(5 * 2 ** attempt)
                continue
            raise RuntimeError(f"OpenAI network error: {type(exc.reason).__name__}") from None
