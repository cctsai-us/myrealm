"""One error type for controllers; main.py turns it into HTTP status + detail={"code", "message"} (same shape as the
HTTPException errors in router/ and dependency/)."""


class AppError(Exception):
    def __init__(self, status: int, code: str, message: str):
        super().__init__(message)
        self.status, self.code, self.message = status, code, message

    @property
    def detail(self) -> dict:
        return {"code": self.code, "message": self.message}
