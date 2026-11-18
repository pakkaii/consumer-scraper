"""Loads config.toml and the .env file, and guards against the wrong Claude billing.

Everything that varies between companies or runs lives in config.toml at the
project root. Secrets live in .env (git-ignored). Nothing in this module ever
prints a secret value, and no error message it raises contains one.
"""

from __future__ import annotations

import os
import tomllib
from pathlib import Path

# Project root = two levels above this file's package folder (src/tone_signal/..).
ROOT = Path(__file__).resolve().parents[2]
CONFIG_PATH = ROOT / "config.toml"
ENV_PATH = ROOT / ".env"


class SetupError(RuntimeError):
    """Something the user has to fix by hand before the run can continue."""


def load_config(path: Path = CONFIG_PATH) -> dict:
    """Read config.toml into a plain dictionary."""
    if not path.exists():
        raise SetupError(f"Config file not found: {path}")
    try:
        with path.open("rb") as handle:
            return tomllib.load(handle)
    except tomllib.TOMLDecodeError as problem:
        raise SetupError(f"{path.name} has a typing mistake: {problem}") from None


def _decode_env_bytes(raw: bytes, path: Path) -> str:
    """Turn the bytes of a .env file into text, whatever Windows saved it as."""
    try:
        if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
            return raw.decode("utf-16")  # PowerShell's ">" and Notepad's "UTF-16" option
        return raw.decode("utf-8-sig")  # plain UTF-8, with or without Notepad's marker
    except UnicodeDecodeError:
        raise SetupError(
            f"{path.name} is saved in an encoding this project cannot read. Open it in "
            "Notepad, choose File > Save As, set Encoding to UTF-8 and save."
        ) from None


def _parse_env_value(value: str) -> str:
    """Strip quotes and trailing '# comments' from the right-hand side of a .env line."""
    value = value.strip()
    if value[:1] in ('"', "'"):
        closing = value.find(value[0], 1)
        if closing != -1:
            return value[1:closing]
    for marker in (" #", "\t#"):
        cut = value.find(marker)
        if cut != -1:
            value = value[:cut]
    return value.strip()


def read_env_file(path: Path | None = None) -> dict[str, str]:
    """Parse KEY=VALUE lines from .env. Blank lines and # comments are ignored."""
    path = ENV_PATH if path is None else path  # looked up at call time so tests can redirect it
    values: dict[str, str] = {}
    if not path.exists():
        return values
    for raw_line in _decode_env_bytes(path.read_bytes(), path).splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        for prefix in ("export ", "set "):
            if key.lower().startswith(prefix):
                key = key[len(prefix) :].strip()
        values[key] = _parse_env_value(value)
    return values


def get_gateway_key() -> str:
    """Return the AI Gateway key from the environment or .env, or explain how to add it.

    The key is checked for stray characters here because a key with a line
    break in it makes the HTTP library raise an error whose text includes the
    key. Rejecting it first keeps the key out of every message.
    """
    key = (os.environ.get("AI_GATEWAY_API_KEY") or read_env_file().get("AI_GATEWAY_API_KEY", "")).strip()
    if not key:
        raise SetupError(
            "AI_GATEWAY_API_KEY is not set. Copy .env.example to .env in the project "
            "folder and paste your Vercel AI Gateway key after the '=' sign."
        )
    if not key.isascii() or not key.isprintable() or any(character.isspace() for character in key):
        raise SetupError(
            "AI_GATEWAY_API_KEY contains a space, line break or unusual character. "
            "Paste the key again on one line, with nothing else after the '=' sign."
        )
    return key


def anthropic_key_locations() -> list[str]:
    """List every place an ANTHROPIC_API_KEY is defined (names of places only, never the value).

    Claude Code bills an API key instead of the Max plan when this variable is
    set, so all Claude scoring must stop if this list is not empty.
    """
    found: list[str] = []
    if os.environ.get("ANTHROPIC_API_KEY"):
        found.append("the current process environment")
    if read_env_file().get("ANTHROPIC_API_KEY"):
        found.append(str(ENV_PATH))
    if os.name == "nt":
        import winreg

        scopes = [
            (winreg.HKEY_CURRENT_USER, "Environment", "Windows user environment variables"),
            (
                winreg.HKEY_LOCAL_MACHINE,
                r"SYSTEM\CurrentControlSet\Control\Session Manager\Environment",
                "Windows system environment variables",
            ),
        ]
        for hive, subkey, label in scopes:
            try:
                with winreg.OpenKey(hive, subkey) as handle:
                    value, _ = winreg.QueryValueEx(handle, "ANTHROPIC_API_KEY")
                    if value:
                        found.append(label)
            except OSError:
                pass  # variable (or key) not present in this scope
    return found


def require_no_anthropic_key() -> None:
    """Stop before any Claude scoring if an Anthropic API key could be billed."""
    found = anthropic_key_locations()
    if found:
        raise SetupError(
            "ANTHROPIC_API_KEY is set in: " + "; ".join(found) + ". Claude Code would bill "
            "that key instead of your Max plan. Remove it, open a new terminal, and rerun."
        )
