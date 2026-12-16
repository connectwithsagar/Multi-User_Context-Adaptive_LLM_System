"""Authenticated Gradio workspace, with per-account conversation state."""
import gradio as gr
from chat_service import MAX_HISTORY_MESSAGES

CSS = """
.gradio-container {max-width: 1280px !important; margin: 0 auto !important;}
#workspace-header {padding: 16px 18px; border: 1px solid var(--border-color-primary);
  border-radius: 16px; background: var(--background-fill-secondary);}
#workspace-header h1 {font-size: 1.8rem; letter-spacing: -0.05em; margin: 0 0 4px;}
#workspace-header p {margin: 0;}
#memory-panel {padding: 16px; border: 1px solid var(--border-color-primary);
  border-radius: 16px; background: var(--background-fill-secondary);}
#chat-view {border-radius: 16px;}
#status-line {font-size: .85rem; min-height: 24px;}
"""


def build_interface(service):
    def account(request: gr.Request):
        return service.identity(request.username if request else None)

    def own_history(state, owner):
        if isinstance(state, dict) and state.get("owner") == owner:
            return service.bounded_history(state.get("messages"))
        return []

    def send(message, remember, state, request: gr.Request):
        try:
            owner = account(request)
            history = own_history(state, owner)
            result = service.send(owner, message, history, remember=bool(remember))
        except PermissionError:
            raise gr.Error("Sign in to continue.") from None
        except ValueError as exc:
            raise gr.Error(str(exc)) from None
        except RuntimeError as exc:
            raise gr.Error(str(exc)) from None
        updated = (history + [
            {"role": "user", "content": message.strip()},
            {"role": "assistant", "content": result.reply},
        ])[-MAX_HISTORY_MESSAGES:]
        status = f"Retrieved {result.memory_count} relevant memories."
        if result.saved:
            status += " Message saved to your memory."
        elif result.warning:
            status += " " + result.warning
        return updated, {"owner": owner, "messages": updated}, "", False, status

    def reset(request: gr.Request):
        try:
            owner = account(request)
        except PermissionError:
            raise gr.Error("Sign in to continue.") from None
        return [], {"owner": owner, "messages": []}, "New conversation started. Saved memory is unchanged."

    def render_memory(request: gr.Request):
        try:
            facts = service.list_memory(account(request))
            return "\n".join(f"{i+1}. {fact}" for i, fact in enumerate(facts)) if facts else "No saved memories."
        except (PermissionError, RuntimeError) as exc:
            raise gr.Error(str(exc)) from None

    def delete_memory(confirm, request: gr.Request):
        if not confirm:
            raise gr.Error("Confirm deletion before clearing stored memory.")
        try:
            owner = account(request)
            service.clear_memory(owner)
        except (PermissionError, RuntimeError) as exc:
            raise gr.Error(str(exc)) from None
        return "No saved memories.", False, [], {"owner": owner, "messages": []}, "Saved memories and this session's conversation cleared."

    with gr.Blocks(title="Context Studio") as app:
        gr.Markdown("# Context Studio\nA private, account-based AI assistant with optional long-term memory.", elem_id="workspace-header")
        session = gr.State(None)
        with gr.Row():
            with gr.Column(scale=3, min_width=320):
                chat = gr.Chatbot(label="Conversation", height=440, sanitize_html=True, elem_id="chat-view", placeholder="Ask a question or share a detail you choose to remember.")
                draft = gr.Textbox(label="Your message", placeholder="Ask anything about your work, studies or ideas…", lines=2, max_lines=5)
                with gr.Row():
                    remember = gr.Checkbox(label="Save this message as a memory", value=False, scale=3)
                    submit = gr.Button("Send", variant="primary", scale=1)
                with gr.Row():
                    new_chat = gr.Button("New conversation")
                    status = gr.Textbox(label="Status", value="Ready", interactive=False, scale=3, elem_id="status-line")
            with gr.Column(scale=1, min_width=260, elem_id="memory-panel"):
                gr.Markdown("### Your memory\nOnly store information you want reused. Saved facts are sent to the model when relevant. Avoid private credentials and sensitive information.")
                view = gr.Textbox(label="Saved entries", value="Select View saved memories.", lines=9, interactive=False)
                show = gr.Button("View saved memories")
                confirm = gr.Checkbox(label="I want to permanently clear my saved entries", value=False)
                clear = gr.Button("Delete saved memory", variant="stop")
                gr.Markdown("**Conversation history** is kept in this server-side session. At most 40 saved messages are retained per account.")
        outputs=[chat, session, draft, remember, status]
        submit.click(send, inputs=[draft, remember, session], outputs=outputs, concurrency_limit=1, concurrency_id="chat", api_visibility="private")
        draft.submit(send, inputs=[draft, remember, session], outputs=outputs, concurrency_limit=1, concurrency_id="chat", api_visibility="private")
        new_chat.click(reset, outputs=[chat, session, status], concurrency_id="chat", concurrency_limit=1, api_visibility="private")
        show.click(render_memory, outputs=view, api_visibility="private")
        clear.click(delete_memory, inputs=confirm, outputs=[view, confirm, chat, session, status], concurrency_id="chat", concurrency_limit=1, api_visibility="private")
    return app


def launch_interface(settings, service):
    app = build_interface(service)
    return app.queue(max_size=24, default_concurrency_limit=2).launch(
        auth=service.accounts.authenticate,
        auth_message="Sign in with your provisioned account. Do not reuse passwords from other services.",
        server_name=settings.host, server_port=settings.port,
        share=False, show_error=False,
        theme=gr.themes.Soft(primary_hue="teal", neutral_hue="slate"),
        css=CSS,
    )
