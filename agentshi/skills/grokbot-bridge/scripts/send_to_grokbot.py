#!/usr/bin/env python3
"""Send a message, reminder, task, or reply from T3 Code (or CLI) to Nosa's Grok Bot webhook."""

from __future__ import annotations

import argparse
from datetime import datetime
import json
import os
from pathlib import Path
import socket
import sys
import urllib.error
import urllib.request


def t3_home() -> Path:
    env_home = os.environ.get("T3CODE_HOME", "").strip()
    if env_home:
        return Path(env_home).expanduser()
    return Path.home() / ".t3"


def default_config_path() -> Path:
    return t3_home() / "userdata" / "secrets" / "grokbot-webhook.json"


def detect_environment_id() -> str:
    env_file = t3_home() / "userdata" / "environment-id"
    if env_file.is_file():
        return env_file.read_text(encoding="utf-8").strip()
    return ""


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Send a message or reminder to Nosa's Grok Bot webhook with T3 thread routing metadata."
    )
    parser.add_argument(
        "message",
        nargs="?",
        default="",
        help="Message text (or omit / pass '-' to read from stdin).",
    )
    parser.add_argument(
        "--message",
        "-m",
        dest="message_flag",
        default="",
        help="Message text (alternative to positional argument).",
    )
    parser.add_argument(
        "--type",
        "-t",
        choices=("message", "reminder", "task", "reply"),
        default="message",
        help="Message category (default: message).",
    )
    parser.add_argument(
        "--from",
        dest="sender",
        default="",
        help="Sender label (default: T3 Code (<hostname>)).",
    )
    parser.add_argument(
        "--thread-id",
        default="",
        help="T3 Code thread ID for reply routing (defaults to $T3CODE_THREAD_ID).",
    )
    parser.add_argument(
        "--environment-id",
        default="",
        help="T3 Code environment ID (defaults to ~/.t3/userdata/environment-id).",
    )
    parser.add_argument(
        "--thread-title",
        default="",
        help="Optional human-readable title of the sending thread.",
    )
    parser.add_argument(
        "--expect-reply",
        action="store_true",
        help="Explicitly ask Grok Bot to reply back to this T3 Code thread.",
    )
    parser.add_argument(
        "--config",
        default="",
        help="Override path to grokbot-webhook.json.",
    )
    parser.add_argument(
        "--timeout",
        type=int,
        default=25,
        help="HTTP request timeout in seconds (default: 25).",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    config_path = Path(args.config).expanduser() if args.config else default_config_path()
    if not config_path.is_file():
        print(
            json.dumps(
                {
                    "ok": False,
                    "error": f"Grok Bot webhook is not configured. Missing: {config_path}",
                },
                indent=2,
            )
        )
        return 1

    message = args.message_flag or args.message
    if not message or message == "-":
        if sys.stdin.isatty():
            print(
                json.dumps(
                    {
                        "ok": False,
                        "error": "Provide a message via --message / positional argument or stdin.",
                    },
                    indent=2,
                )
            )
            return 1
        message = sys.stdin.read()

    message = message.strip()
    if not message:
        print(json.dumps({"ok": False, "error": "Message cannot be empty."}, indent=2))
        return 1

    try:
        cfg = json.loads(config_path.read_text(encoding="utf-8-sig"))
    except Exception as exc:
        print(json.dumps({"ok": False, "error": f"Failed to read {config_path}: {exc}"}, indent=2))
        return 1

    url = str(cfg.get("url", "")).strip()
    key = str(cfg.get("key", "")).strip()
    if not url or not key:
        print(
            json.dumps(
                {
                    "ok": False,
                    "error": f"Invalid config in {config_path}: expected non-empty 'url' and 'key'.",
                },
                indent=2,
            )
        )
        return 1

    hostname = socket.gethostname()
    sender = args.sender.strip() or f"T3 Code ({hostname})"
    thread_id = args.thread_id.strip() or os.environ.get("T3CODE_THREAD_ID", "").strip()
    environment_id = args.environment_id.strip() or detect_environment_id()
    thread_title = args.thread_title.strip()
    sent_at = datetime.now().astimezone().isoformat(timespec="seconds")

    header_lines = [f"[From: {sender} | Type: {args.type} | Sent: {sent_at}]"]
    if thread_id:
        header_lines.append(f"[ThreadId: {thread_id}]")
    if environment_id:
        header_lines.append(f"[EnvironmentId: {environment_id}]")
    if thread_title:
        header_lines.append(f"[ThreadTitle: {thread_title}]")

    if thread_id:
        reply_hint = (
            f'To reply back into this exact T3 Code thread, POST to Nosa\'s T3 Code Inbox webhook '
            f'with "reply_to_thread_id": "{thread_id}"'
        )
        if environment_id:
            reply_hint += f' and "environment_id": "{environment_id}"'
        reply_hint += "."
        if args.expect_reply:
            header_lines.append(f"[Reply requested: {reply_hint}]")
        else:
            header_lines.append(f"[Reply routing: {reply_hint}]")
    elif args.expect_reply:
        header_lines.append(
            "[Reply requested: send your response back via Nosa's T3 Code Inbox webhook.]"
        )

    context_text = "\n".join(header_lines) + "\n\n" + message
    body_bytes = json.dumps({"context": context_text}, ensure_ascii=False).encode("utf-8")

    req = urllib.request.Request(
        url,
        data=body_bytes,
        method="POST",
        headers={
            "Authorization": f"Bearer {key}",
            "Content-Type": "application/json; charset=utf-8",
            "User-Agent": "t3-grokbot-bridge/1.0",
        },
    )

    try:
        with urllib.request.urlopen(req, timeout=args.timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            try:
                parsed = json.loads(raw) if raw.strip() else None
            except json.JSONDecodeError:
                parsed = raw
            out = {
                "ok": True,
                "status": resp.status,
                "type": args.type,
                "threadId": thread_id or None,
                "environmentId": environment_id or None,
                "response": parsed,
            }
            print(json.dumps(out, indent=2))
            return 0
    except urllib.error.HTTPError as exc:
        err_body = ""
        try:
            err_body = exc.read().decode("utf-8", errors="replace")
        except Exception:
            pass
        print(
            json.dumps(
                {
                    "ok": False,
                    "status": exc.code,
                    "error": str(exc),
                    "body": err_body,
                },
                indent=2,
            )
        )
        return 1
    except Exception as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, indent=2))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
