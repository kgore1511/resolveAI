import json
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


class ResolveAIAPIError(RuntimeError):
    """Raised when the support API cannot complete a request."""


class ResolveAIClient:
    def __init__(self, base_url: str, timeout: float = 60):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    def start_conversation(
        self, question: str, order_number: str | None = None
    ) -> dict:
        payload = {"question": question}
        if order_number:
            payload["order_number"] = order_number
        return self._request("POST", "/api/v1/conversations", payload)

    def reply(self, conversation_id: str, message: str) -> dict:
        return self._request(
            "POST",
            f"/api/v1/conversations/{conversation_id}/messages",
            {"message": message},
        )

    def _request(self, method: str, path: str, payload: dict | None = None) -> dict:
        body = json.dumps(payload).encode("utf-8") if payload is not None else None
        request = Request(
            f"{self.base_url}{path}",
            data=body,
            headers={"Content-Type": "application/json"},
            method=method,
        )
        try:
            with urlopen(request, timeout=self.timeout) as response:
                result = json.loads(response.read().decode("utf-8"))
        except HTTPError as error:
            details = error.read().decode("utf-8", errors="replace")
            raise ResolveAIAPIError(
                f"Support API returned HTTP {error.code}: {details}"
            ) from error
        except URLError as error:
            raise ResolveAIAPIError(
                f"Could not connect to the support API at {self.base_url}: {error.reason}"
            ) from error
        except (UnicodeDecodeError, json.JSONDecodeError) as error:
            raise ResolveAIAPIError(
                "Support API returned an invalid JSON response."
            ) from error

        if not isinstance(result, dict):
            raise ResolveAIAPIError("Support API returned an unexpected response.")
        return result
