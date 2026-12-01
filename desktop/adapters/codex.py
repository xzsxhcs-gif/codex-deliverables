"""Manual events and an explicit wrapper for a user-launched Codex CLI/test command."""

import argparse
import os
from pathlib import Path
import shutil
import subprocess
from ..events import Mailbox


def run(argv=None, mailbox=None):
    parser = argparse.ArgumentParser(description="Clawd Mini 本地事件")
    parser.add_argument(
        "action",
        choices=["running", "testing", "completed", "failed", "idle", "exec", "test"],
    )
    parser.add_argument("args", nargs=argparse.REMAINDER)
    args = parser.parse_args(argv)
    box = mailbox or Mailbox()
    if args.action not in ("exec", "test"):
        if args.args:
            parser.error("手动事件不接受额外数据")
        box.put("codex", args.action)
        return 0
    command = args.args
    if command[:1] == ["--"]:
        command = command[1:]
    if args.action == "exec":
        command = ["codex", "exec", *command]
    if not command:
        parser.error("请在 -- 后填写测试命令")
    executable = shutil.which(command[0])
    if not executable:
        box.put("codex", "failed")
        return 127
    if (
        os.name == "nt"
        and args.action == "exec"
        and Path(executable).suffix.lower() in (".cmd", ".bat")
    ):
        # Call the npm entry point directly; prompt text stays one ordinary argument.
        cli = Path(executable).parent / "node_modules/@openai/codex/bin/codex.js"
        node = shutil.which("node.exe")
        if not cli.is_file() or not node:
            box.put("codex", "failed")
            return 127
        command = [node, str(cli), *command[1:]]
    else:
        command = [executable, *command[1:]]
    box.put("codex", "testing" if args.action == "test" else "running")
    try:
        # Inherit the user's terminal. Never capture or persist input/output.
        result = subprocess.run(command, check=False).returncode
    except KeyboardInterrupt:
        result = 130
    except OSError:
        result = 126
    box.put("codex", "completed" if result == 0 else "failed")
    return result


if __name__ == "__main__":
    raise SystemExit(run())
