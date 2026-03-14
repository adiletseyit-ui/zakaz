import json
import os
import time
import asyncio
from typing import Callable, Optional, Awaitable
from colorama import Fore, Back, Style


class TranscriptRecorder:
    def __init__(self):
        self.events = []
        self.session_id = f"session_{int(time.time())}"
        self.log_dir = "transcripts"
        os.makedirs(self.log_dir, exist_ok=True)

    def log(self, event_type, content, **kwargs):
        event = {
            "timestamp": time.time(),
            "type": event_type,
            "content": content,
            **kwargs
        }
        self.events.append(event)
    
    def save(self):
        filepath = os.path.join(self.log_dir, f"{self.session_id}.json")
        try:
            with open(filepath, 'w', encoding='utf-8') as f:
                json.dump(self.events, f, indent=2, ensure_ascii=False)
            return filepath
        except Exception as e:
            print(f"Failed to save transcript: {e}")
            return None


# Global recorder instance
recorder = TranscriptRecorder()

# Global WebSocket broadcast hook (set by server.py)
_ws_broadcast_hook: Optional[Callable[[str, str], Awaitable[None]]] = None


def set_ws_broadcast_hook(hook: Callable[[str, str], Awaitable[None]]):
    """Set the WebSocket broadcast function for streaming logs."""
    global _ws_broadcast_hook
    _ws_broadcast_hook = hook


def _broadcast(event_type: str, message: str):
    """Fire-and-forget broadcast to WebSocket clients."""
    if _ws_broadcast_hook:
        try:
            # Create task for async broadcast (non-blocking)
            loop = asyncio.get_event_loop()
            if loop.is_running():
                asyncio.create_task(_ws_broadcast_hook(event_type, message))
        except Exception:
            pass  # Don't break logging if broadcast fails


class AgentLogger:
    """Structured logging with color coding for different actors.
    
    Logs to:
    1. Console (colorized)
    2. Transcript file (JSON)
    3. WebSocket clients (if hook is set)
    """
    
    @staticmethod
    def info(text: str):
        """General info message."""
        print(f"{Fore.WHITE}[INFO]{Style.RESET_ALL} {text}")
        recorder.log("info", text)
        _broadcast("info", text)
    
    @staticmethod
    def thought(text: str):
        """Main agent's reasoning."""
        print(f"{Fore.CYAN}[THOUGHT]{Style.RESET_ALL} {text}")
        recorder.log("thought", text)
        _broadcast("thought", text)
    
    @staticmethod
    def action(tool_name: str, args: dict):
        """Tool invocation."""
        arg_str = json.dumps(args, ensure_ascii=False) if args else ""
        if len(arg_str) > 200:
            arg_str = arg_str[:197] + "..."
        message = f"{tool_name}({arg_str})"
        print(f"{Fore.BLUE}[ACTION]{Style.RESET_ALL} {message}")
        recorder.log("action", tool_name, args=args)
        _broadcast("action", message)

    @staticmethod
    def tool_call(tool_name: str, args: dict):
        """Alias for action (used in main.py)"""
        AgentLogger.action(tool_name, args)

    @staticmethod
    def observation(text: str):
        """Result from tool or environment."""
        short_text = text[:150] + "..." if len(text) > 150 else text
        print(f"{Fore.GREEN}[OBSERVATION]{Style.RESET_ALL} {short_text}")
        recorder.log("observation", text)
        _broadcast("observation", short_text)
    
    @staticmethod
    def subagent(text: str):
        """Sub-agent output."""
        print(f"{Fore.MAGENTA}[SUB-AGENT]{Style.RESET_ALL} {text}")
        recorder.log("subagent", text)
        _broadcast("subagent", text)
    
    @staticmethod
    def error(text: str):
        """Error message."""
        print(f"{Fore.RED}[ERROR]{Style.RESET_ALL} {text}")
        recorder.log("error", text)
        _broadcast("error", text)

    @staticmethod
    def system_error(traceback_text: str):
        """System level error with traceback."""
        print(f"{Fore.RED}[SYSTEM ERROR]{Style.RESET_ALL} See transcript for stack trace")
        recorder.log("system_error", traceback_text)
        _broadcast("system_error", "See transcript for stack trace")
    
    @staticmethod
    def success(text: str):
        """Success message."""
        print(f"{Fore.GREEN}[SUCCESS]{Style.RESET_ALL} {text}")
        recorder.log("success", text)
        _broadcast("success", text)

    @staticmethod
    def metrics(data: dict):
        """Log performance metrics."""
        recorder.log("metrics", "Session Metrics", data=data)
        _broadcast("metrics", json.dumps(data, ensure_ascii=False))

    @staticmethod
    def save_transcript():
        path = recorder.save()
        if path:
            print(f"\n{Fore.CYAN}📝 Transcript saved to: {path}{Style.RESET_ALL}")
            print(f"   (Use this file for Stage 3 Optimization analysis)")
