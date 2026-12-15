"""Optional staging ingress boundary, independent of household session auth."""

import hmac

from starlette.responses import JSONResponse

HEADER = b"x-nutriplan-staging-token"
HEALTH_PROBES = {"/health/live", "/health/ready"}


class StagingAccessMiddleware:
    def __init__(self, app, *, enabled=False, token=None):
        self.app = app
        self.enabled = enabled
        if enabled and not token:
            raise ValueError("Staging access cannot be enabled without a token")
        self.token = token.encode("ascii") if token else b""

    async def __call__(self, scope, receive, send):
        if not self.enabled or scope["type"] not in {"http", "websocket"}:
            return await self.app(scope, receive, send)

        public_probe = (
            scope["type"] == "http"
            and scope["method"] == "GET"
            and scope["path"] in HEALTH_PROBES
        )
        tokens = [
            value
            for name, value in scope.get("headers", [])
            if name.lower() == HEADER
        ]
        authenticated = len(tokens) == 1 and hmac.compare_digest(tokens[0], self.token)
        if not public_probe and not authenticated:
            if scope["type"] == "websocket":
                return await send({"type": "websocket.close", "code": 1008})
            return await JSONResponse(
                {
                    "error": {
                        "code": "STAGING_ACCESS_DENIED",
                        "message": "Access denied",
                    }
                },
                status_code=403,
                headers={"Cache-Control": "no-store"},
            )(scope, receive, send)

        # Do not expose the gateway credential to downstream routes/loggers.
        forwarded = dict(scope)
        forwarded["headers"] = [
            (name, value)
            for name, value in scope.get("headers", [])
            if name.lower() != HEADER
        ]

        async def no_store(message):
            if message["type"] == "http.response.start":
                message = dict(message)
                message["headers"] = [
                    (name, value)
                    for name, value in message.get("headers", [])
                    if name.lower() != b"cache-control"
                ] + [(b"cache-control", b"no-store")]
            await send(message)

        await self.app(forwarded, receive, no_store)
