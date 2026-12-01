"""Project one currently executing node into a small read-only response."""

import math


def snapshot(registry, last_node=None):
    if not registry or not registry.prompt_id:
        return {}
    # Copy first: ComfyUI's execution thread updates this structure concurrently.
    entries = registry.nodes.copy()
    running = [
        (k, v.copy())
        for k, v in entries.items()
        if getattr(v.get("state"), "value", None) == "running"
    ]
    if not running:
        return {}
    key, state = next(((k, v) for k, v in running if k == last_node), running[-1])
    data = {"prompt_id": registry.prompt_id, "node": str(key)}
    node = registry.dynprompt.get_node(key)
    if isinstance(node, dict) and isinstance(node.get("class_type"), str):
        data["class_type"] = node["class_type"]
    v, m = state.get("value"), state.get("max")
    if (
        type(v) in (int, float)
        and type(m) in (int, float)
        and math.isfinite(v)
        and math.isfinite(m)
        and 0 <= v <= m
        and m > 0
        and (m > 1 or v > 0)
        and int(v) == v
        and int(m) == m
    ):
        data.update(value=int(v), max=int(m))
        return {"type": "progress", "data": data}
    return {"type": "executing", "data": data}
