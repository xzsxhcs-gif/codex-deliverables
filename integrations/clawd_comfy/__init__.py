"""Optional read-only ComfyUI route, no nodes or changes to execution hooks."""

from aiohttp import web
from server import PromptServer
from .snapshot import snapshot

try:
    from comfy_execution.progress import get_progress_state
except ImportError:
    get_progress_state = None

NODE_CLASS_MAPPINGS = {}


@PromptServer.instance.routes.get("/clawd-mini/progress")
async def progress(request):
    if request.remote not in {"127.0.0.1", "::1"}:
        raise web.HTTPForbidden()
    if get_progress_state is None:
        raise web.HTTPNotImplemented()
    try:
        data = snapshot(
            get_progress_state(), getattr(PromptServer.instance, "last_node_id", None)
        )
    except (AttributeError, KeyError, RuntimeError, TypeError):
        data = {}
    return web.json_response(data)
