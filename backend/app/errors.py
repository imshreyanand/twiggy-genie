from fastapi import Request
from fastapi.responses import JSONResponse


class DomainError(Exception):
    def __init__(
        self, code: str, message: str, status: int = 400, details: dict | None = None
    ):
        super().__init__(message)
        self.code, self.message, self.status, self.details = (
            code,
            message,
            status,
            details,
        )

    def envelope(self):
        error = {"code": self.code, "message": self.message}
        if self.details is not None:
            error["details"] = self.details
        return {"ok": False, "error": error}


async def domain_error_handler(request: Request, error: DomainError):
    return JSONResponse(status_code=error.status, content=error.envelope())
