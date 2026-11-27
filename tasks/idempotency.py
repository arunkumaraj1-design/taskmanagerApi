import json
from threading import RLock

from rest_framework import status
from rest_framework.response import Response

from .errors import error_response


_responses = {}
_lock = RLock()


def _body_fingerprint(data):
    return json.dumps(data, sort_keys=True, separators=(",", ":"), default=str)


def execute_idempotently(request, operation):
    key = request.headers.get("Idempotency-Key")
    if not key:
        return operation()

    cache_key = (request.method.upper(), request.path, key)
    fingerprint = _body_fingerprint(request.data)
    with _lock:
        cached = _responses.get(cache_key)
        if cached is not None:
            if cached[0] != fingerprint:
                return error_response(
                    "IDEMPOTENCY_CONFLICT",
                    "This Idempotency-Key was already used with a different request body",
                    [{"field": "Idempotency-Key", "issue": "must match the original request body"}],
                    status.HTTP_422_UNPROCESSABLE_ENTITY,
                )
            return Response(cached[1], status=cached[2])

        response = operation()
        if 200 <= response.status_code < 300:
            _responses[cache_key] = (fingerprint, response.data, response.status_code)
        return response
