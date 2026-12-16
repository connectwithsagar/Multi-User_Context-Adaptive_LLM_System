# Context Studio — Multi-User Context-Adaptive LLM System

A Python and Gradio conversational AI workspace that retrieves relevant saved facts per authenticated account and sends bounded context to Google Gemini. MongoDB retains only the messages a user explicitly chooses to save.

> This is a portfolio-grade demonstration of account-scoped memory and lexical retrieval, not a production identity platform or semantic vector database.

## Workspace preview

![Context Studio workspace showing a sample chat and account memory controls](docs/workspace-preview.jpg)

*Local screenshot using synthetic account data and a simulated response; not a live Gemini result.*

## Features

- **Account-scoped memory:** Gradio authenticates operator-provisioned users. Server callbacks obtain the authenticated username from the request, not a textbox.
- **Context optimization:** Select up to five relevant memories using word overlap, with recency as a tie-breaker; bound the recent chat history.
- **User-controlled retention:** Saving is off by default. Users can view or delete their saved facts. At most 40 facts of up to 500 characters are retained per account.
- **Conversational UI:** Multi-turn chat, memory controls, new-conversation action, status feedback, and a responsive Gradio layout.
- **Gemini integration:** Bounded prompts, configurable model, timeout, generic provider errors, and separate system instructions.
- **Modular testing:** Authentication, isolation, retrieval, history limits, opt-in persistence and failure handling are testable without external services.

## Architecture

```mermaid
flowchart TD
    U["User"] --> A["Gradio login"]
    A --> S["Chat service"]
    S --> M["MongoDB: authenticated account memory"]
    M --> R["Bounded lexical retrieval: up to 5 facts"]
    R --> S
    S --> G["Gemini API"]
    G --> S
    S --> U
    S -->|"Explicit opt-in"| M
```

| Module | Purpose |
| --- | --- |
| `auth.py` | Password hashing and account authentication |
| `provision_user.py` | Generate a salted scrypt account hash locally |
| `chat_service.py` | Validate identity, limit context, orchestrate generation and memory |
| `memory.py` | Scoped MongoDB storage and lexical retrieval |
| `genapicall.py` | Gemini SDK adapter |
| `gradio_interface.py` | Chat and memory-management interface |
| `config.py`, `app.py` | Deployment settings and application startup |
| `tests/test_core.py` | Offline regression tests |

## Getting started

Use Python 3.12 (tested), a MongoDB instance, and a Gemini API key.

```bash
git clone https://github.com/connectwithsagar/Multi-User_Context-Adaptive_LLM_System.git
cd Multi-User_Context-Adaptive_LLM_System
python -m venv .venv
```

Activate the environment with `source .venv/bin/activate` (Linux/macOS) or `.venv\Scripts\Activate.ps1` (Windows PowerShell), then:

```bash
pip install -r requirements.txt
python provision_user.py
```

The provisioning command asks for a username and a password without echoing the password, then prints one JSON mapping entry with a salted password hash. Use a separate account and password for each person. To provision multiple users, combine the generated entries into **one JSON object**; never put passwords or account hashes in the repository.

Copy `.env.example` to `.env` and configure these values locally:

| Variable | Purpose |
| --- | --- |
| `MONGO_URI` | MongoDB connection string |
| `GOOGLE_API_KEY` | Gemini API key |
| `APP_USERS_JSON` | JSON mapping of provisioned username to generated scrypt hash |
| `GEMINI_MODEL` | Model ID; default `gemini-2.5-flash` |
| `GRADIO_SERVER_NAME` | Default `127.0.0.1` for local access |
| `GRADIO_SERVER_PORT` | Default 7860 |

```bash
python app.py
```

Visit http://localhost:7860 and sign in. The app fails at startup when required configuration is missing. Do not use real credentials in source or shared screenshots.

## How memory works

1. Sign in; the server associates callbacks with the authenticated account.
2. Enter a question. The service selects related saved facts using lexical overlap and includes up to 12 bounded recent conversation messages.
3. Gemini receives the query, selected facts and recent context. Prompts and relevant memories are transmitted to Google to generate a response.
4. To save a new fact, tick **Save this message as a memory** before sending. The text is stored only after a successful generation.
5. Open **View saved memories** to inspect entries. Use the confirmed delete control to delete your stored entries and clear your current conversation.

No vector embeddings, document RAG, identity inference, or automatic extraction of facts are implemented. Conversation history is session-scoped, not synchronized to other devices. Avoid credentials or sensitive details in messages.

## Running tests

```bash
python -m unittest discover -s tests -v
```

The tests use fake memory and generator implementations or a mocked collection. They do not require real API keys, cloud access, or a running MongoDB instance.

## Hosting on Hugging Face Spaces

The earlier project listed [this Hugging Face demo](https://huggingface.co/spaces/Sagar8528/Multi-User_Context-Adaptive_LLM_System). The upgraded GitHub code has not been deployed there automatically.

Before updating that Space:

- Provision operator-controlled accounts and configure the three required values in Spaces Secrets.
- Verify the chosen Gradio runtime and Python version, and set the host to `0.0.0.0` with the required port (typically 7860).
- Deploy and test login, account isolation, consent, memory deletion and real Gemini/MongoDB connectivity.
- Do not expose the old username-only version to untrusted users. Old memory was not protected by authenticated identity.
- Existing legacy documents in `personal_memory.users` are deliberately not migrated. New memories are in `personal_memory.authenticated_memory_v2`. Review, restrict, or remove legacy records only after deciding how to handle them.

For broader production use add managed identity, rate limiting, abuse protection, TLS, a restricted database user, privacy/retention policies, observability and integration testing. Gradio login is a demonstration-level access control; don't treat it as an enterprise authentication system.

## Development roadmap

- Semantic retrieval and retrieval-quality benchmarks
- Managed identities and cross-device conversation threads
- Explicit memory editing, export and deletion auditing
- Deployment monitoring and reproducible provider integration tests
