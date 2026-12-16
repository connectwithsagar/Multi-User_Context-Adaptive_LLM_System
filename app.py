from auth import Accounts
from chat_service import ChatService
from config import load_settings
from genapicall import GeminiGenerator
from memory import connect_store


def main():
    from gradio_interface import launch_interface
    try:
        settings = load_settings()
        accounts = Accounts(settings.accounts_json)
        client, store = connect_store(settings.mongo_uri)
    except (ValueError, RuntimeError) as exc:
        raise SystemExit(str(exc)) from None
    try:
        generator = GeminiGenerator(settings.google_api_key, settings.model)
        launch_interface(settings, ChatService(accounts, store, generator))
    finally:
        client.close()


if __name__ == "__main__":
    main()
