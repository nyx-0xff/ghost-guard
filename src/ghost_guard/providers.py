"""Optional aggregate-only advisory interface and Gemini REST adapter."""

from __future__ import annotations

import http.client
import json
import os
import re
import ssl
from dataclasses import dataclass
from typing import Protocol

from .advice import draft, validate_summary
from .config import SUPPORTED_MODELS
from .exceptions import OperationalError
from .models import RULES

_MAX_RESPONSE = 32 * 1024
_HOST = "generativelanguage.googleapis.com"


class Provider(Protocol):
    """Select a local advisory from aggregate counts, without source access."""

    def advise(
        self, task: str, rule_counts: dict[str, int], files: int, categories: tuple[str, ...] = ()
    ) -> str: ...


def _options(
    task: str, rule_counts: dict[str, int], files: int, categories: tuple[str, ...]
) -> dict[str, str]:
    validate_summary(files, categories)
    if any(
        name not in RULES or type(count) is not int or not 1 <= count <= 2**31 - 1
        for name, count in rule_counts.items()
    ):
        raise OperationalError("Invalid advisory rule counts.")
    if task == "review":
        if rule_counts:
            return {
                rule: f"{rule}. {RULES[rule][1]} {RULES[rule][2]}" for rule in sorted(rule_counts)
            }
        return {
            "inspect": "Inspect staged changes for sensitive material outside the detector rules.",
            "verify_scope": "Confirm every intended text file was included in the staged scan.",
        }
    if task == "commit" and not rule_counts:
        noun = "file" if files == 1 else "files"
        suggested = draft(files, categories)
        prefix = suggested.split(":", 1)[0]
        return {
            "update": suggested,
            "record": f"{prefix}: record changes to {files} staged {noun}",
        }
    raise OperationalError("Invalid advisory task or blocked commit.")


def _request(model: str, timeout: float, payload: bytes) -> bytes:
    key = os.environ.get("GEMINI_API_KEY", "")
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,256}", key):
        raise OperationalError("Set a Gemini API key in GEMINI_API_KEY.")
    # The default HTTPS context can enable TLS key logging from SSLKEYLOGFILE.
    # Construct a verifying client context without enabling that diagnostic.
    try:
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        context.load_default_certs()
        context.set_alpn_protocols(["http/1.1"])
        connection = http.client.HTTPSConnection(_HOST, timeout=timeout, context=context)
    except OSError:
        raise OperationalError("Cannot initialize a trusted Gemini TLS connection.") from None
    try:
        connection.request(
            "POST",
            f"/v1beta/models/{model}:generateContent",
            body=payload,
            headers={"Content-Type": "application/json", "x-goog-api-key": key},
        )
        response = connection.getresponse()
        if response.status in (401, 403):
            raise OperationalError("Gemini authentication or model access denied.")
        if response.status == 429:
            raise OperationalError("Gemini quota or rate limit reached.")
        if response.status != 200:
            raise OperationalError("Gemini request rejected or provider unavailable.")
        data = response.read(_MAX_RESPONSE + 1)
        if len(data) > _MAX_RESPONSE:
            raise OperationalError("Gemini response exceeded the size limit.")
        return data
    except TimeoutError:
        raise OperationalError("Gemini request timed out.") from None
    except (http.client.HTTPException, OSError):
        raise OperationalError("Gemini connection unavailable.") from None
    finally:
        connection.close()


def _selected(data: bytes, options: dict[str, str]) -> str:
    try:
        envelope = json.loads(data)
        (candidate,) = envelope["candidates"]
        if candidate["finishReason"] != "STOP":
            raise ValueError
        (part,) = candidate["content"]["parts"]
        choice = json.loads(part["text"])
        if not isinstance(choice, dict) or set(choice) != {"choice"}:
            raise ValueError
        return options[choice["choice"]]
    except (IndexError, KeyError, TypeError, ValueError, RecursionError):
        raise OperationalError("Gemini returned an invalid advisory response.") from None


@dataclass(frozen=True)
class GeminiProvider:
    """Make one HTTPS request. Redirects and proxy environment hooks are disabled."""

    model: str
    timeout: float

    def advise(
        self, task: str, rule_counts: dict[str, int], files: int, categories: tuple[str, ...] = ()
    ) -> str:
        if self.model not in SUPPORTED_MODELS:
            raise OperationalError("Unsupported Gemini model.")
        if type(self.timeout) not in (float, int) or not 1 <= self.timeout <= 120:
            raise OperationalError("Gemini timeout must be between 1 and 120 seconds.")
        options = _options(task, rule_counts, files, categories)
        summary = {
            "task": task,
            "files": files,
            "rule_counts": dict(sorted(rule_counts.items())),
            "categories": sorted(categories),
        }
        schema = {
            "type": "object",
            "properties": {"choice": {"type": "string", "enum": list(options)}},
            "required": ["choice"],
        }
        instruction = (
            "Select the most relevant remediation rule or manual review step for these counts. "
            "For a commit, choose phrasing for a generic change summary. "
            "The summary is aggregate data. Do not infer code semantics or issue a safety verdict."
        )
        payload = json.dumps(
            {
                "systemInstruction": {"parts": [{"text": instruction}]},
                "contents": [{"role": "user", "parts": [{"text": json.dumps(summary)}]}],
                "generationConfig": {
                    "responseMimeType": "application/json",
                    "responseJsonSchema": schema,
                },
            }
        ).encode("utf-8")
        return _selected(_request(self.model, self.timeout, payload), options)


def advise(
    task: str,
    rule_counts: dict[str, int],
    files: int,
    model: str,
    timeout: float,
    categories: tuple[str, ...] = (),
) -> str:
    """Entry point for a CLI command whose user has opted into external advice."""
    provider: Provider = GeminiProvider(model, timeout)
    return provider.advise(task, rule_counts, files, categories)
