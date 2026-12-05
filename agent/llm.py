"""OpenRouter client with model fallback, response cache ('cassettes') and usage/cost tracking.

Provider: any OpenAI-compatible chat-completions API. Keys are read from FOREMAN_LLM_API_KEY, OPENROUTER_API_KEY or GROQ_API_KEY
(first found); FOREMAN_LLM_BASE_URL overrides the endpoint (defaults to OpenRouter, or Groq if only GROQ_API_KEY is set).

Modes (env FOREMAN_LLM_MODE): auto (live if OPENROUTER_API_KEY is set, else off) | live | replay | off.
Models (env FOREMAN_MODELS, comma separated, tried in order). Pin explicit IDs after testing: free models
change often. Default 'openrouter/free' is a router for free models, good for development only.
"""
import hashlib
import json
import os
import time
import urllib.error
import urllib.request

OPENROUTER = "https://openrouter.ai/api/v1"
GROQ = "https://api.groq.com/openai/v1"


class LLMError(Exception):
    pass


def _urllib_transport(url, headers, body, timeout):
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, {"error": e.read().decode()[:300]}
    except Exception as e:  # timeouts, DNS...
        return 599, {"error": str(e)}


class LLMClient:
    def __init__(self, api_key=None, models=None, mode=None, cassette_dir=None, transport=None, timeout=60, sleep=time.sleep, base_url=None):
        env = os.environ
        key_env = next((k for k in ("FOREMAN_LLM_API_KEY", "OPENROUTER_API_KEY", "GROQ_API_KEY") if env.get(k)), None)
        self.api_key = api_key if api_key is not None else (env.get(key_env) if key_env else None)
        default_base = GROQ if (key_env == "GROQ_API_KEY" and not env.get("FOREMAN_LLM_BASE_URL")) else OPENROUTER
        self.base_url = (base_url or env.get("FOREMAN_LLM_BASE_URL") or default_base).rstrip("/")
        self.url = self.base_url + "/chat/completions"
        self.openrouter = "openrouter.ai" in self.base_url
        default_models = "openrouter/free" if self.openrouter else ("llama-3.3-70b-versatile" if "groq" in self.base_url else "")
        self.models = models or [m.strip() for m in env.get("FOREMAN_MODELS", default_models).split(",") if m.strip()]
        mode = mode or env.get("FOREMAN_LLM_MODE", "auto")
        self.mode = ("live" if self.api_key else "off") if mode == "auto" else mode
        self.cassette_dir = cassette_dir or env.get("FOREMAN_CASSETTES", os.path.join(os.path.dirname(os.path.dirname(__file__)), "cassettes"))
        self.transport, self.timeout, self.sleep = transport or _urllib_transport, timeout, sleep
        self.calls = []

    @property
    def available(self):
        return self.mode in ("live", "replay")

    def _key(self, model, messages):
        return hashlib.sha256(json.dumps({"m": model, "msgs": messages}, sort_keys=True).encode()).hexdigest()[:24]

    def chat_json(self, messages, temperature=0.1):
        """Returns (text, info). Raises LLMError if no model could answer."""
        if self.mode == "off":
            raise LLMError("LLM disabled (no OPENROUTER_API_KEY); using offline planner")
        os.makedirs(self.cassette_dir, exist_ok=True)
        last = "no models configured"
        for model in self.models:
            path = os.path.join(self.cassette_dir, self._key(model, messages) + ".json")
            if os.path.exists(path):
                with open(path) as f:
                    c = json.load(f)
                self.calls.append({"model": model, "cached": True, "latency_s": 0.0, "prompt_tokens": 0, "completion_tokens": 0, "cost": 0.0})
                return c["text"], {"model": model, "cached": True}
            if self.mode == "replay":
                last = "replay mode: no recorded response for this prompt"
                continue
            body = {"model": model, "messages": messages, "temperature": temperature, "response_format": {"type": "json_object"}}
            headers = {"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"}
            if self.openrouter:
                body["usage"] = {"include": True}
                headers["X-Title"] = "Foreman (Kaya hackathon)"
            for attempt in range(2):
                t0 = time.time()
                status, data = self.transport(self.url, headers, body, self.timeout)
                dt = time.time() - t0
                if status == 200 and data.get("choices"):
                    text = data["choices"][0]["message"]["content"]
                    u = data.get("usage") or {}
                    self.calls.append({"model": data.get("model", model), "cached": False, "latency_s": round(dt, 2),
                                       "prompt_tokens": u.get("prompt_tokens", 0), "completion_tokens": u.get("completion_tokens", 0),
                                       "cost": u.get("cost", 0.0) or 0.0})  # cost is only reported by OpenRouter
                    with open(path, "w") as f:
                        json.dump({"text": text, "model": model}, f)
                    return text, {"model": model, "cached": False}
                last = f"{model}: HTTP {status} {str(data)[:120]}"
                if status in (429, 502, 503, 599) and attempt == 0:
                    self.sleep(1.0)
                    continue
                break   # try next model in the chain
        raise LLMError(last)

    def usage(self):
        live = [c for c in self.calls if not c["cached"]]
        return {"mode": self.mode, "provider": "openrouter" if self.openrouter else self.base_url, "models": self.models, "calls": len(self.calls), "cached_calls": len(self.calls) - len(live),
                "prompt_tokens": sum(c["prompt_tokens"] for c in live), "completion_tokens": sum(c["completion_tokens"] for c in live),
                "cost_usd": round(sum(c["cost"] for c in live), 6),
                "avg_latency_s": round(sum(c["latency_s"] for c in live) / len(live), 2) if live else 0.0}
