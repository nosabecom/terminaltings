#!/usr/bin/env python3
"""Save Nosa's Dot webhook URL and optional auth key locally with user-only permissions."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import subprocess
from urllib.parse import urlparse


def t3_home() -> Path:
    env_home = os.environ.get("T3CODE_HOME", "").strip()
    if env_home:
        return Path(env_home).expanduser()
    return Path.home() / ".t3"


def restrict_permissions(path: Path) -> None:
    if os.name == "nt":
        ps = (
            f"$p = '{str(path).replace(chr(39), chr(39) * 2)}'; "
            "$acl = Get-Acl -LiteralPath $p; "
            "$acl.SetAccessRuleProtection($true, $false); "
            "$id = [System.Security.Principal.WindowsIdentity]::GetCurrent().Name; "
            "$rule = New-Object System.Security.AccessControl.FileSystemAccessRule($id, 'FullControl', 'Allow'); "
            "$acl.SetAccessRule($rule); "
            "Set-Acl -LiteralPath $p -AclObject $acl"
        )
        subprocess.run(
            ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", ps],
            check=True,
            capture_output=True,
            text=True,
        )
    else:
        os.chmod(path, 0o600)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Save Dot webhook URL and optional key from files into ~/.t3/userdata/secrets/dot-webhook.json."
    )
    parser.add_argument("--url-file", required=True, help="Path to file containing the webhook URL.")
    parser.add_argument(
        "--key-file",
        default="",
        help="Optional path to file containing the webhook Bearer key / secret token.",
    )
    parser.add_argument(
        "--auth-header",
        default="Authorization",
        help="HTTP header name for the key (default: Authorization).",
    )
    parser.add_argument(
        "--auth-prefix",
        default="Bearer ",
        help="Prefix before the key in the auth header (default: 'Bearer '; pass '' for none).",
    )
    parser.add_argument(
        "--payload-field",
        default="context",
        help="JSON key for the formatted message body (default: context).",
    )
    args = parser.parse_args()

    url = Path(args.url_file).read_text(encoding="utf-8-sig").strip()
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise SystemExit("Webhook URL must be a valid http:// or https:// URL.")

    key = ""
    if args.key_file:
        key = Path(args.key_file).read_text(encoding="utf-8-sig").strip()
        if args.auth_header.lower() == "authorization" and args.auth_prefix.lower() == "bearer ":
            match = re.match(r"^(?:authorization:\s*)?bearer\s+(.+)$", key, flags=re.IGNORECASE)
            if match:
                key = match.group(1).strip()

    secret_dir = t3_home() / "userdata" / "secrets"
    secret_dir.mkdir(parents=True, exist_ok=True)
    if os.name != "nt":
        os.chmod(secret_dir, 0o700)

    config_path = secret_dir / "dot-webhook.json"
    payload = {
        "url": url,
        "key": key,
        "authHeader": args.auth_header.strip() or "Authorization",
        "authPrefix": args.auth_prefix,
        "payloadField": args.payload_field.strip() or "context",
        "updatedAt": datetime.now(timezone.utc).isoformat(),
    }
    config_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    restrict_permissions(config_path)

    print(
        f"Saved Dot webhook config to {config_path} "
        f"(host={parsed.hostname}, hasKey={bool(key)}, keyLength={len(key)}, "
        f"authHeader={payload['authHeader']}, payloadField={payload['payloadField']})."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
