"""Last-resort text model that runs on the GitHub runner's CPU: Llama 3.2 3B Instruct (Q4 GGUF) via llama.cpp.

Free and unlimited, but slow (roughly 8-15 tokens/second on a 4-core runner) and weaker than Gemini, so it is
only used when the free cloud providers are unavailable. The package and the ~2 GB model are installed on
first use and cached by the workflow between runs.
"""
import os
import subprocess
import sys

from . import config

_llm = None
WHEELS = "https://abetlen.github.io/llama-cpp-python/whl/cpu"


def _ensure_package():
    try:
        import llama_cpp  # noqa: F401
        return
    except ImportError:
        pass
    print("installing llama-cpp-python (first use of the local text model)...", flush=True)
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "llama-cpp-python",
                    "--extra-index-url", WHEELS], check=True, timeout=1500)


def _model_path():
    from huggingface_hub import hf_hub_download
    return hf_hub_download(config.LOCAL_LLM_REPO, config.LOCAL_LLM_FILE)


def load():
    global _llm
    if _llm is None:
        _ensure_package()
        from llama_cpp import Llama
        _llm = Llama(model_path=_model_path(), n_ctx=12288, n_threads=os.cpu_count() or 4, verbose=False)
    return _llm


def chat(prompt, system=None, temperature=0.8, max_tokens=4000):
    llm = load()
    msgs = ([{"role": "system", "content": system}] if system else []) + [{"role": "user", "content": prompt}]
    out = llm.create_chat_completion(messages=msgs, temperature=temperature, max_tokens=max_tokens,
                                     response_format={"type": "json_object"})
    return out["choices"][0]["message"]["content"]
