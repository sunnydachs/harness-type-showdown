"""HTTP client for the harness experiment."""

import json
import urllib.request
import urllib.error
from typing import Dict, Any, List, Optional


class ChatClient:
    """Client for calling the chat completions API."""
    
    def __init__(
        self,
        base_url: str,
        model: str,
        api_key: str = "dummy",
        timeout: int = 120,
        run_label: str = ""
    ):
        self.base_url = base_url
        self.model = model
        self.api_key = api_key
        self.timeout = timeout
        self.run_label = run_label
    
    def chat(
        self,
        messages: List[Dict[str, Any]],
        tool_schemas: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """Send a chat completion request."""
        url = f"{self.base_url.rstrip('/')}/chat/completions"
        
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "X-Framework": "harness",
            "X-Run-Label": self.run_label,
        }
        
        body = {
            "model": self.model,
            "messages": messages,
            "tools": tool_schemas,
            "temperature": 0,
            "max_tokens": 4096,
        }
        
        data = json.dumps(body).encode('utf-8')
        req = urllib.request.Request(url, data=data, headers=headers, method="POST")
        
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as response:
                response_data = json.loads(response.read().decode('utf-8'))
        except urllib.error.HTTPError as e:
            raise RuntimeError(f"HTTP {e.code}: {e.reason}")
        
        choice = response_data["choices"][0]
        message = choice["message"]
        
        tool_calls = []
        if message.get("tool_calls"):
            for tc in message["tool_calls"]:
                # Parse arguments from JSON string if needed
                args = tc["function"]["arguments"]
                if isinstance(args, str):
                    args = json.loads(args)
                tool_calls.append({
                    "id": tc["id"],
                    "name": tc["function"]["name"],
                    "arguments": args,
                })
        
        usage = response_data.get("usage", {})
        return {
            "content": message.get("content", "") or "",
            "tool_calls": tool_calls,
            "usage": {
                "prompt_tokens": usage.get("prompt_tokens", 0),
                "completion_tokens": usage.get("completion_tokens", 0),
                "total_tokens": usage.get("total_tokens", 0),
            },
            "finish_reason": choice.get("finish_reason", ""),
        }
