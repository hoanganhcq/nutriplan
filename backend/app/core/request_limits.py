"""Bound request streams before the multipart parser can fill temporary storage."""

from starlette.exceptions import HTTPException
from starlette.responses import JSONResponse


class RequestLimitMiddleware:
    def __init__(self, app, max_bytes):
        self.app = app
        self.max_bytes = max_bytes

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        headers = dict(scope.get("headers", []))
        length = headers.get(b"content-length")
        if length is not None:
            try:
                if int(length) < 0:
                    raise ValueError
                too_large = int(length) > self.max_bytes
            except ValueError:
                return await JSONResponse(
                    {
                        "error": {
                            "code": "VALIDATION_ERROR",
                            "message": "Invalid Content-Length",
                        }
                    },
                    status_code=400,
                )(scope, receive, send)
            if too_large:
                return await JSONResponse(
                    {
                        "error": {
                            "code": "FILE_TOO_LARGE",
                            "message": "Request body too large",
                        }
                    },
                    status_code=413,
                )(scope, receive, send)
        received = 0

        async def limited_receive():
            nonlocal received
            message = await receive()
            if message["type"] == "http.request":
                received += len(message.get("body", b""))
                if received > self.max_bytes:
                    raise HTTPException(413, "Request body too large")
            return message

        await self.app(scope, limited_receive, send)
