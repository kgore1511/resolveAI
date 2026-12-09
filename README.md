# ResolveAI

## Support API

Run the API from the repository root after configuring the required `.env`
settings:

```powershell
uv run uvicorn app.api.main:app --reload
```

Interactive API documentation is available at `http://127.0.0.1:8000/docs`.

### Streamlit chat interface

Start the API in one terminal, then launch the UI in another:

```powershell
uv run streamlit run app/ui/streamlit_app.py
```

By default, the UI connects to `http://127.0.0.1:8000`. Set
`RESOLVEAI_API_URL` or change the address in the UI sidebar to use another API
instance.

### Start a conversation

```http
POST /api/v1/conversations
Content-Type: application/json

{"question": "What is your return policy?"}
```

The response includes a `conversation_id`, a `status` (`completed` or
`awaiting_input`), and the customer-facing `reply`. If input is needed,
`required_input` identifies it as `order_number` or `ticket_approval`.

### Resume a conversation

```http
POST /api/v1/conversations/{conversation_id}/messages
Content-Type: application/json

{"message": "ORD-1001"}
```

Use the same endpoint to answer a ticket-creation confirmation (for example,
`{"message": "yes"}`). Repeat while the response status is `awaiting_input`.
`GET /api/v1/conversations/{conversation_id}` returns the latest status and
pending prompt. The API also provides `GET /health`.

The current graph uses an in-memory checkpoint saver. Conversation state is
available only to the running API process and is lost when that process
restarts; use a persistent LangGraph checkpointer for multi-worker or
production deployments.

The API currently has no authentication. Keep it on a trusted network until
authentication and authorization are added.