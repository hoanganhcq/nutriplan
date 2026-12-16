"""Bounded, auditable chat completion across the configured LLM providers."""

import json
import logging
import math
import random
import re
import socket
import time
from abc import ABC, abstractmethod
from collections import OrderedDict
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from email.utils import parsedate_to_datetime
from hashlib import sha256
from http.client import HTTPException
from threading import Lock
from typing import ClassVar
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

from app.core.config import settings
from app.core.llm_privacy import redact_secrets

logger = logging.getLogger("uvicorn.error").getChild("llm")
PROVIDER_ORDER = ("groq", "gemini", "local")
# Only select a production text model that the authenticated model list contains.
GROQ_AUTO_MODELS = ("openai/gpt-oss-120b", "openai/gpt-oss-20b")
GROQ_FALLBACK_MODELS = (
    "qwen/qwen3.8-27b",
    "llama-3.3-70b-versatile",
    "llama-3.1-8b-instant",
)
_CHAT_PATH = "/chat/completions"
_MAX_BODY = 128 * 1024
_CACHE_SECONDS = 90
_MODEL_SECONDS = 600
_COOLDOWN_SECONDS = 30
_MAX_RETRY_WAIT = 6
_RETRYABLE = {"rate_limited", "timed_out", "provider_unavailable"}
_STATE_LOCK = Lock()
_CACHE: OrderedDict = OrderedDict()
_MODELS: OrderedDict = OrderedDict()
_CIRCUITS: dict = {}
_MODEL_COOLDOWNS: dict = {}


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


@dataclass(frozen=True)
class Provider(ABC):
    name: ClassVar[str]
    endpoint: str
    model: str
    keys: tuple[str, ...] = field(repr=False)

    @property
    def identity(self):
        return (
            self.name,
            self.endpoint,
            sha256("\0".join(self.keys).encode()).digest(),
        )

    @abstractmethod
    def request_options(self, max_tokens, timeout):
        """Return the provider's model and request parameters."""

    def response_format(self, model, schema):
        return {"type": "json_object"}

    def chat(self, messages, max_tokens, deadline, schema):
        options = self.request_options(max_tokens, _request_timeout(deadline))
        payload = {
            **options,
            "messages": messages,
            "response_format": self.response_format(options["model"], schema),
            "temperature": 0,
        }
        reply = _exchange(self, self.endpoint, payload, _request_timeout(deadline))
        return options["model"], _decode(reply, self.keys)


class GroqProvider(Provider):
    name = "groq"

    def _options_for_model(self, model, max_tokens):
        options = {"model": model, "max_completion_tokens": max_tokens}
        if model.startswith("openai/gpt-oss-"):
            options["reasoning_effort"] = "low"
        elif model.startswith("qwen/qwen3"):
            options["reasoning_effort"] = "none"
        return options

    def request_options(self, max_tokens, timeout):
        model = _discover_groq_model(self, timeout)
        return self._options_for_model(model, max_tokens)

    def chat(self, messages, max_tokens, deadline, schema):
        models = _discover_groq_models(self, _request_timeout(deadline))
        now = time.monotonic()
        with _STATE_LOCK:
            ready = [
                m
                for m in models
                if _MODEL_COOLDOWNS.get((self.identity, m), 0) <= now
            ]
        ordered = ready or list(models)
        last_error = None
        for index, model in enumerate(ordered):
            options = self._options_for_model(model, max_tokens)
            payload = {
                **options,
                "messages": messages,
                "response_format": self.response_format(model, schema),
                "temperature": 0,
            }
            try:
                reply = _exchange(
                    self, self.endpoint, payload, _request_timeout(deadline)
                )
                return model, _decode(reply, self.keys)
            except ProviderError as exc:
                last_error = exc
                if (
                    exc.reason
                    in {
                        "rate_limited",
                        "request_rejected",
                        "invalid_response",
                        "provider_unavailable",
                        "timed_out",
                    }
                    and len(models) > 1
                ):
                    if exc.reason == "rate_limited":
                        wait_s = max(_COOLDOWN_SECONDS, min(exc.retry_after, 900))
                        with _STATE_LOCK:
                            _MODEL_COOLDOWNS[(self.identity, model)] = (
                                time.monotonic() + wait_s
                            )
                    if index + 1 < len(ordered) and time.monotonic() < deadline:
                        continue
                raise
        raise last_error or ProviderError("model_not_available")

    def response_format(self, model, schema):
        if schema is None or model not in GROQ_AUTO_MODELS:
            return super().response_format(model, schema)
        return {
            "type": "json_schema",
            "json_schema": {
                "name": "nutriplan_response",
                "strict": True,
                "schema": schema,
            },
        }


class GeminiProvider(Provider):
    name = "gemini"

    def request_options(self, max_tokens, timeout):
        options = {"model": self.model, "max_tokens": max_tokens}
        if urlsplit(self.endpoint).hostname == "generativelanguage.googleapis.com":
            options["reasoning_effort"] = "none"
        return options


class LocalProvider(Provider):
    name = "local"

    def request_options(self, max_tokens, timeout):
        try:
            with socket.create_connection(
                (settings.local_llm_host, settings.local_llm_port),
                timeout=min(timeout, 0.35),
            ):
                pass
        except OSError:
            raise ProviderError("local_unavailable") from None
        return {"model": self.model, "max_tokens": max_tokens}

    def response_format(self, model, schema):
        if schema is None:
            return super().response_format(model, schema)
        return {"type": "json_object", "schema": schema}


@dataclass(frozen=True)
class Completion:
    value: object = field(default=None, repr=False)
    llm_provider: str = "kb_fallback"
    llm_model: str | None = None
    latency_ms: int = 0
    fallback_reason: str | None = None
    guardrails: str | None = None

    def verified(self, passed):
        if passed:
            return replace(self, guardrails="passed")
        reason = f"{self.llm_provider}:guardrails_rejected"
        return replace(
            self,
            value=None,
            llm_provider="kb_fallback",
            llm_model=None,
            fallback_reason=",".join(filter(None, (self.fallback_reason, reason))),
            guardrails="remediated",
        )


class ProviderError(Exception):
    def __init__(self, reason: str, retry_after: float = 0):
        super().__init__(reason)
        self.reason = reason
        self.retry_after = retry_after


def enabled() -> bool:
    return bool(settings.llm_provider_order or _keys(settings.groq_api_key)) and (
        settings.llm_provider != "tryflama_demo"
    )


def _keys(*secrets) -> tuple[str, ...]:
    return tuple(
        dict.fromkeys(
            key.strip()
            for secret in secrets
            if secret
            for key in secret.get_secret_value().split(",")
            if key.strip()
        )
    )


def _model_id(model, secrets=()):
    return (
        isinstance(model, str)
        and re.fullmatch(r"[\w./:-]{1,100}", model, re.ASCII)
        and redact_secrets(model, secrets) == model
    )


def _remote(provider_type: type[Provider], endpoint, model, keys):
    try:
        url = urlsplit(endpoint)
    except ValueError:
        return None
    if (
        url.scheme == "https"
        and url.hostname
        and url.username is None
        and not url.query
        and not url.fragment
        and keys
        and _model_id(model, keys)
    ):
        return provider_type(endpoint, model, keys)
    return None


def local_url():
    host = settings.local_llm_host
    host = f"[{host}]" if ":" in host else host
    return f"http://{host}:{settings.local_llm_port}/v1{_CHAT_PATH}"


def provider(name):
    if name == "groq":
        return _remote(
            GroqProvider,
            settings.groq_base_url.rstrip("/") + _CHAT_PATH,
            settings.groq_model,
            _keys(settings.groq_api_key),
        )
    if name == "gemini":
        if settings.openai_base_url:
            return _remote(
                GeminiProvider,
                settings.openai_base_url.rstrip("/") + _CHAT_PATH,
                settings.openai_model,
                _keys(
                    settings.openai_api_key,
                    settings.openai_api_key_backup,
                    settings.openai_api_keys,
                ),
            )
        return _remote(
            GeminiProvider,
            settings.medical_llm_url or "",
            settings.medical_llm_model,
            _keys(settings.medical_llm_api_key),
        )
    if name == "local":
        keys = _keys(settings.local_medical_llm_api_key)
        if _model_id(settings.local_llm_model, keys):
            return LocalProvider(local_url(), settings.local_llm_model, keys)
    return None


def order():
    if settings.llm_provider_order:
        return tuple(name.strip() for name in settings.llm_provider_order.split(","))
    return PROVIDER_ORDER if settings.llm_fallback_local else PROVIDER_ORDER[:-1]


def remote_configured():
    return any(provider(name) for name in order() if name != "local")


def smoke_blocker():
    if settings.llm_provider == "tryflama_demo" or order()[0] == "local":
        return "Kiểm thử này cần chọn Groq hoặc Gemini và cấu hình khóa API ở backend."
    name = order()[0]
    if name == "groq" and not _keys(settings.groq_api_key):
        return "Thiếu GROQ_API_KEY trong backend/.env."
    if provider(name) is None:
        return f"Cần cấu hình URL HTTPS, model và khóa API hợp lệ cho {name}."
    return None


def smoke():
    return complete(
        "live_smoke",
        [
            {
                "role": "system",
                "content": 'Trả đúng đối tượng JSON {"message":"Xin chào"}.',
            },
            {"role": "user", "content": "Hãy chào bằng tiếng Việt."},
        ],
        lambda output: (
            output.get("message") if output.get("message") == "Xin chào" else None
        ),
        max_tokens=256,
        smoke=True,
    )


def _retry_after(value):
    if not value:
        return 0
    try:
        seconds = float(value)
    except ValueError:
        try:
            seconds = parsedate_to_datetime(value).timestamp() - time.time()
        except (ValueError, OverflowError, TypeError):
            return 0
    return max(seconds, 0) if math.isfinite(seconds) else 0


def _exchange(service, endpoint, payload, timeout):
    opener = (
        build_opener(NoRedirect(), ProxyHandler({}))
        if service.name == "local"
        else build_opener(NoRedirect())
    )
    headers = {"Accept": "application/json", "User-Agent": "NutriPlan/0.1"}
    if payload is not None:
        headers["Content-Type"] = "application/json"
    if service.keys:
        headers["Authorization"] = f"Bearer {service.keys[0]}"
    request = Request(
        endpoint,
        data=json.dumps(payload, ensure_ascii=False).encode()
        if payload is not None
        else None,
        headers=headers,
        method="GET" if payload is None else "POST",
    )
    try:
        with opener.open(request, timeout=timeout) as response:
            return json.loads(response.read(_MAX_BODY))
    except HTTPError as exc:
        code = exc.code
        retry = (
            _retry_after(exc.headers.get("Retry-After"))
            if code == 429 and exc.headers
            else 0
        )
        exc.close()
        reason = {
            401: "unauthorized",
            403: "permission_denied",
            429: "rate_limited",
        }.get(code, "provider_unavailable" if code >= 500 else "request_rejected")
        raise ProviderError(reason, retry) from None
    except URLError as exc:
        reason = (
            "timed_out"
            if isinstance(exc.reason, TimeoutError)
            else "provider_unavailable"
        )
        raise ProviderError(reason) from None
    except TimeoutError:
        raise ProviderError("timed_out") from None
    except (OSError, HTTPException):
        raise ProviderError("provider_unavailable") from None
    except ValueError:
        raise ProviderError("invalid_response") from None


def _remember(cache, key, value):
    with _STATE_LOCK:
        cache[key] = (time.monotonic(), value)
        cache.move_to_end(key)
        if len(cache) > 128:
            cache.popitem(last=False)


def _cached(cache, key, max_age):
    with _STATE_LOCK:
        found = cache.get(key)
        if found and time.monotonic() - found[0] < max_age:
            cache.move_to_end(key)
            return found[1]
    return None


def clear_cache():
    """Flush in-memory LLM response cache (e.g., when KB files change)."""
    with _STATE_LOCK:
        _CACHE.clear()


def _discover_groq_models(service, timeout):
    key = service.identity, service.model
    if found := _cached(_MODELS, key, _MODEL_SECONDS):
        return (found,) if isinstance(found, str) else found
    raw = _exchange(
        service, service.endpoint.removesuffix(_CHAT_PATH) + "/models", None, timeout
    )
    if not isinstance(raw, dict) or not isinstance(raw.get("data"), list):
        raise ProviderError("invalid_model_list")
    available = {
        item["id"]
        for item in raw["data"]
        if isinstance(item, dict)
        and _model_id(item.get("id"), service.keys)
        and item.get("active") is not False
    }
    choices = (
        (*GROQ_AUTO_MODELS, *GROQ_FALLBACK_MODELS)
        if service.model == "auto"
        else (service.model,)
    )
    selected = tuple(name for name in choices if name in available)
    if not selected:
        raise ProviderError("model_not_available")
    _remember(_MODELS, key, selected)
    return selected


def _discover_groq_model(service, timeout):
    return _discover_groq_models(service, timeout)[0]


def _blocked(key):
    with _STATE_LOCK:
        state = _CIRCUITS.get(key)
        return state[2] if state and state[1] > time.monotonic() else None


def _failed(service, error):
    reason = error.reason
    with _STATE_LOCK:
        failures, _, _ = _CIRCUITS.get(service.identity, (0, 0, ""))
        failures += 1
        cooldown = (
            max(_COOLDOWN_SECONDS, error.retry_after)
            if failures >= 2
            or reason in {"unauthorized", "permission_denied", "local_unavailable"}
            else error.retry_after
        )
        _CIRCUITS[service.identity] = failures, time.monotonic() + cooldown, reason
    if reason in {"unauthorized", "permission_denied"}:
        logger.warning(
            "LLM provider %s rejected the request (%s)", service.name, reason
        )


def _decode(response, secrets):
    try:
        answer = redact_secrets(
            response["choices"][0]["message"]["content"].strip(), secrets
        )
        lines = answer.splitlines()
        if len(lines) >= 3 and lines[0].startswith("```") and lines[-1] == "```":
            answer = "\n".join(lines[1:-1])
        value = json.loads(answer)
        if isinstance(value, dict):
            return value
    except (AttributeError, KeyError, IndexError, TypeError, ValueError):
        pass
    raise ProviderError("invalid_response")


def _request_timeout(deadline):
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise ProviderError("timeout_budget")
    return min(settings.llm_timeout_s, remaining)


def complete(
    operation,
    messages,
    validate: Callable,
    *,
    max_tokens=640,
    cache_scope=None,
    schema=None,
    smoke=False,
):
    started = time.monotonic()
    names = order()[:1] if smoke else order()
    services = [provider(name) for name in names]
    deadline = started + min(settings.llm_timeout_s * len(names), 24)
    causes = []
    digest = sha256(
        json.dumps(
            [operation, cache_scope, messages, max_tokens, schema], sort_keys=True
        ).encode()
    ).digest()
    for index, (name, service) in enumerate(zip(names, services, strict=True)):
        if service is None:
            causes.append(f"{name}:not_configured")
            continue
        if reason := _blocked(service.identity):
            causes.append(f"{name}:{reason}")
            continue
        cache_key = service.identity, service.model, digest
        if not smoke and (cached := _cached(_CACHE, cache_key, _CACHE_SECONDS)):
            return replace(
                cached, latency_ms=0, fallback_reason=",".join(causes) or None
            )
        retries = 0 if smoke else settings.llm_max_retries
        remaining_providers = sum(other is not None for other in services[index + 1 :])
        provider_deadline = deadline - remaining_providers * min(
            2.0, settings.llm_timeout_s / 2
        )
        for attempt in range(retries + 1):
            try:
                model, answer = service.chat(
                    messages, max_tokens, provider_deadline, schema
                )
                value = validate(answer)
                if value is None:
                    raise ProviderError("invalid_output")
            except ProviderError as error:
                delay = max(error.retry_after, 0.25 * 2**attempt) + random.uniform(
                    0, 0.15
                )
                if (
                    attempt < retries
                    and error.reason in _RETRYABLE
                    and delay <= _MAX_RETRY_WAIT
                    and time.monotonic() + delay < provider_deadline
                ):
                    time.sleep(delay)
                    continue
                _failed(service, error)
                causes.append(f"{name}:{error.reason}")
                break
            with _STATE_LOCK:
                _CIRCUITS.pop(service.identity, None)
            result = Completion(
                value,
                name,
                model,
                round((time.monotonic() - started) * 1000),
                ",".join(causes) or None,
            )
            if not smoke:
                _remember(_CACHE, cache_key, result)
            return result
    return Completion(
        latency_ms=round((time.monotonic() - started) * 1000),
        fallback_reason=",".join(causes) or "no_provider",
        guardrails=None if smoke else "not_run",
    )


def metadata(result):
    return {
        key: getattr(result, key)
        for key in (
            "llm_provider",
            "llm_model",
            "latency_ms",
            "fallback_reason",
            "guardrails",
        )
    }


def record(operation, result, *, violations=()):
    event = metadata(result)
    if violations:
        event["guardrail_codes"] = sorted(
            {code.split(":", 1)[0] for code in violations}
        )
    logger.info("LLM %s %s", operation, json.dumps(event, ensure_ascii=True))
