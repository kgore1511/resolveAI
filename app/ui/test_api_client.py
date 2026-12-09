import json
from io import BytesIO
from unittest.mock import patch

from app.ui.api_client import ResolveAIAPIError, ResolveAIClient


class _Response:
    def __init__(self, payload: dict):
        self.content = json.dumps(payload).encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        return False

    def read(self):
        return self.content


def test_start_conversation_sends_question_to_api():
    client = ResolveAIClient("http://localhost:8000/")
    with patch(
        "app.ui.api_client.urlopen",
        return_value=_Response({"status": "completed", "reply": "Policy answer"}),
    ) as open_url:
        result = client.start_conversation("What is your return policy?")

    request = open_url.call_args.args[0]
    assert request.full_url == "http://localhost:8000/api/v1/conversations"
    assert json.loads(request.data) == {"question": "What is your return policy?"}
    assert result["reply"] == "Policy answer"


def test_reply_posts_message_to_existing_conversation():
    client = ResolveAIClient("http://localhost:8000")
    with patch(
        "app.ui.api_client.urlopen",
        return_value=_Response({"status": "completed", "reply": "Order details"}),
    ) as open_url:
        client.reply("conversation-id", "ORD-1001")

    request = open_url.call_args.args[0]
    assert request.full_url.endswith(
        "/api/v1/conversations/conversation-id/messages"
    )
    assert json.loads(request.data) == {"message": "ORD-1001"}


def test_api_invalid_json_is_reported():
    client = ResolveAIClient("http://localhost:8000")
    response = _Response({})
    response.content = b"not-json"
    response.read = lambda: BytesIO(response.content).read()
    with patch("app.ui.api_client.urlopen", return_value=response):
        try:
            client.start_conversation("Hello")
        except ResolveAIAPIError as error:
            assert "invalid JSON" in str(error)
        else:
            raise AssertionError("Invalid API JSON should raise ResolveAIAPIError.")
