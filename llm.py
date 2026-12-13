"""呼叫 LLM，只收 JSON；回的不是 JSON 就給 None。金鑰只從環境變數讀。"""
import json
import os
import urllib.request


def ask(prompt):
    body = {"model": "deepseek-flash", "messages": [{"role": "user", "content": prompt}], "max_tokens": 8000, "response_format": {"type": "json_object"}}
    req = urllib.request.Request("https://api.deepseek.com/chat/completions", data=json.dumps(body).encode(),
                                 headers={"Authorization": "Bearer " + os.environ["DEEPSEEK_API_KEY"], "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=100) as r:
        said = json.load(r)["choices"][0]["message"]["content"]
    try:
        return json.loads(said)
    except (TypeError, ValueError, RecursionError):
        return None
