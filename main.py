import asyncio
import os
import sys
import time
from typing import Optional, List, Dict, Any
from anthropic import Anthropic
from dotenv import load_dotenv
from colorama import Fore, Style, init as colorama_init

from config.system_prompts import get_main_prompt
from tools.browser_tools import BrowserToolsWrapper
from tools.dom_subagent import DOMSubAgent
from tools.definitions import get_agent_tools
from utils.mcp_client import MCPBrowserClient
from utils.logger import AgentLogger
from utils.security import security_middleware

colorama_init()
load_dotenv()
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY")

# Success patterns for early termination
SUCCESS_PATTERNS = [
    "task_complete", "заказ оформлен", "успешно", "order placed", "applied successfully",
    "application submitted", "email deleted", "spam cleared", "purchased", "оплачено"
]


class BrowserAgent:
    """Main orchestrator for the autonomous browser agent."""
    
    def __init__(self, task: str, mcp_client: 'MCPBrowserClient', interactive: bool = True):
        self.task = task
        self.interactive = interactive
        if not ANTHROPIC_API_KEY:
            raise ValueError("API Key missing")
        self.client = Anthropic(api_key=ANTHROPIC_API_KEY)
        self.model = os.getenv("ANTHROPIC_MODEL", "claude-haiku-4-5-20251001")
        self.messages = []
        
        self.mcp_client = mcp_client
        api_key = os.environ.get("ANTHROPIC_API_KEY", "")
        self.browser_tools = BrowserToolsWrapper(mcp_client, api_key)
        
        self.dom_agent = DOMSubAgent(ANTHROPIC_API_KEY)
        self.step_count = 0
        self.max_steps = 50  # Reduced from 70 (faster termination)
        self.consecutive_errors = 0
        self.memory_store = {}
        
        # Dynamic max_tokens
        self.current_max_tokens = 500
        
        # Rate limit handling
        self.rate_limit_count = 0
        self.fallback_model = "claude-3-haiku-20240307"  # Cheaper fallback
        
        # Action history for duplicate detection
        self.last_actions = []  # Track last 3 actions
        
        # Metrics
        self.metrics = {
            "input_tokens": 0,
            "output_tokens": 0,
            "tool_calls": 0,
            "tool_errors": 0,
            "start_time": 0,
            "duration": 0
        }

    async def run(self):
        """Main ReAct loop with optimizations."""
        
        self.metrics["start_time"] = time.time()
        base_prompt = get_main_prompt(self.task)
        memory_block = ""
        system_prompt = base_prompt + memory_block
        
        self.messages.append({"role": "user", "content": f"Task: {self.task}"})
        
        while self.step_count < self.max_steps:
            self.step_count += 1
            AgentLogger.info(f"Step {self.step_count}/{self.max_steps}")
            
            # Dynamic memory injection
            if self.memory_store:
                memory_block = "\n[MEMORY]\n" + "\n".join([f"{k}: {v}" for k, v in self.memory_store.items()])
                system_prompt = base_prompt + memory_block

            try:
                response = self.client.messages.create(
                    model=self.model,
                    max_tokens=self.current_max_tokens,
                    system=system_prompt,
                    messages=self.messages,
                    tools=get_agent_tools()
                )
                
                # Track usage
                if hasattr(response, 'usage'):
                    self.metrics["input_tokens"] += response.usage.input_tokens
                    self.metrics["output_tokens"] += response.usage.output_tokens
                
                # Dynamic max_tokens adjustment
                if response.stop_reason == "max_tokens":
                    self.current_max_tokens = min(1200, self.current_max_tokens + 200)
                    AgentLogger.info(f"Increased max_tokens to {self.current_max_tokens}")

            except Exception as e:
                error_str = str(e)
                if "429" in error_str or "529" in error_str or "rate" in error_str.lower():
                    self.rate_limit_count += 1
                    wait_time = min(60, 10 * self.rate_limit_count)  # Progressive backoff
                    AgentLogger.error(f"Rate limit #{self.rate_limit_count}, waiting {wait_time}s...")
                    
                    # Switch to fallback model after 3 rate limits
                    if self.rate_limit_count >= 3 and self.model != self.fallback_model:
                        AgentLogger.info(f"Switching to fallback model: {self.fallback_model}")
                        self.model = self.fallback_model
                    
                    await asyncio.sleep(wait_time)
                    self.step_count -= 1
                    continue
                elif "credit" in error_str.lower() or "balance" in error_str.lower():
                    AgentLogger.error("API credits exhausted. Stopping.")
                    break
                else:
                    AgentLogger.error(f"LLM Error: {e}")
                    break
            
            # Log thoughts and check for early termination
            for block in response.content:
                if hasattr(block, 'text'):
                    AgentLogger.thought(block.text)
                    text_lower = block.text.lower()
                    success_signals = [
                        "task_complete", "task_failed",
                        "successfully extracted", "successfully read",
                        "spam cleared", "emails deleted",
                        "задача выполнена", "успешно"
                    ]
                    if any(sig in text_lower for sig in success_signals):
                        AgentLogger.info("✅ Early termination triggered by agent signal.")
                        self.metrics["duration"] = time.time() - self.metrics["start_time"]
                        return block.text, self.metrics
            
            # Prepare message content (may be modified by fallback)
            message_content = []
            for block in response.content:
                if block.type == "text":
                    message_content.append({"type": "text", "text": block.text})
                elif block.type == "tool_use":
                    message_content.append({
                        "type": "tool_use", 
                        "id": block.id, 
                        "name": block.name, 
                        "input": block.input
                    })
            
            self.messages.append({"role": "assistant", "content": message_content})
            
            # Handle tool calls
            tool_results = []
            has_tool_use = any(block.type == "tool_use" for block in response.content)
            
            # --- FALLBACK: Check for XML tool calls if standard tool_use is missing ---
            if not has_tool_use:
                for block in response.content:
                    if hasattr(block, 'text'):
                        # Look for <invoke name="..."><parameter name="...">...</parameter></invoke>
                        import re
                        match = re.search(r'<invoke name="([^"]+)">(.*?)</invoke>', block.text, re.DOTALL)
                        if match:
                            tool_name = match.group(1).strip()
                            xml_args = match.group(2)
                            
                            # Simple arg extractor: <parameter name="key">value</parameter>
                            args = {}
                            arg_matches = re.finditer(r'<parameter name="([^"]+)"(?:>| />)(.*?)(?:</parameter>|$)', xml_args, re.DOTALL)
                            for am in arg_matches:
                                args[am.group(1)] = am.group(2).strip()
                            
                            AgentLogger.info(f"Fixed malformed tool call: {tool_name}")
                            safe_id = f"fallback_{str(time.time()).replace('.', '_')}"
                            
                            # CRITICAL: Update history to look like a tool call so API doesn't error 400
                            # Append a tool_use block to the assistant's previous message content
                            self.messages[-1]["content"].append({
                                "type": "tool_use",
                                "id": safe_id,
                                "name": tool_name,
                                "input": args
                            })
                            
                            result = await self._execute_tool(tool_name, args)
                            tool_results.append({
                                "type": "tool_result",
                                "tool_use_id": safe_id,
                                "content": str(result)
                            })
                            has_tool_use = True
            # --- END FALLBACK ---

            # Check for task completion
            if hasattr(response, 'stop_reason') and response.stop_reason == "end_turn" and not has_tool_use:
                AgentLogger.info("Task finished.")
                break
            
            # PROTECTION: If no tool_use blocks, nudge the LLM to use tools
            if not has_tool_use:
                self.consecutive_errors += 1
                AgentLogger.error(f"No tool use detected (attempt {self.consecutive_errors}/3). Nudging agent...")
                self.messages.append({
                    "role": "user", 
                    "content": "You must use one of the available tools. Do not output XML tags. Use the tools provided to continue the task."
                })
                if self.consecutive_errors >= 3:
                    AgentLogger.error("Agent stuck without tools. Forcing perception.")
                    # Force a perception call by injecting it
                    self.messages.append({
                        "role": "user",
                        "content": "Call get_perception now to see the current page state."
                    })
                    self.consecutive_errors = 0
                continue
            
            if self.consecutive_errors >= 3:
                AgentLogger.error("Too many errors. Auto-recovering with perception.")
                self.messages.append({"role": "user", "content": "Errors detected. Call get_perception to recover."})
                self.consecutive_errors = 0

            for block in response.content:
                if block.type == "tool_use":
                    tool_name = block.name.strip()
                    tool_args = block.input
                    
                    self.metrics["tool_calls"] += 1
                    
                    checked_args = security_middleware(tool_name, tool_args)
                    if checked_args is None:
                        tool_results.append({
                            "type": "tool_result",
                            "tool_use_id": block.id,
                            "content": "Action denied by security policy."
                        })
                        continue
                    
                    AgentLogger.action(tool_name, tool_args)
                    
                    # Duplicate action detection (skip for perception/navigation tools)
                    perception_tools = {"get_perception", "scroll", "scan_page", "wait"}
                    if tool_name not in perception_tools:
                        action_sig = f"{tool_name}:{hash(str(tool_args))}"
                        self.last_actions.append(action_sig)
                        if len(self.last_actions) > 5:
                            self.last_actions.pop(0)
                        
                        # Warn if repeating same action 3+ times
                        if self.last_actions.count(action_sig) >= 3:
                            AgentLogger.error(f"Repeated action detected: {tool_name}")
                            tool_results.append({
                                "type": "tool_result",
                                "tool_use_id": block.id,
                                "content": f"WARNING: You called {tool_name} 3+ times with same args. Try a different approach or say TASK_COMPLETE/TASK_FAILED."
                            })
                            continue
                    
                    try:
                        result = await self._execute_tool(tool_name, checked_args)
                        
                        # Check for success patterns in result
                        if any(p in str(result).lower() for p in SUCCESS_PATTERNS):
                            AgentLogger.info(f"🎯 Success pattern detected in result!")
                        
                        tool_results.append({
                            "type": "tool_result",
                            "tool_use_id": block.id,
                            "content": result
                        })
                        
                        if "error" not in str(result).lower():
                            self.consecutive_errors = 0
                        else:
                            self.consecutive_errors += 1
                    
                    except Exception as e:
                        AgentLogger.error(f"Tool Error: {e}")
                        self.metrics["tool_errors"] += 1
                        tool_results.append({
                            "type": "tool_result",
                            "tool_use_id": block.id,
                            "content": f"Error: {str(e)}"
                        })
                        self.consecutive_errors += 1
            
            if tool_results:
                self.messages.append({"role": "user", "content": tool_results})
            
            await asyncio.sleep(0.01)

        self.metrics["duration"] = time.time() - self.metrics["start_time"]
        
        final_msg = self.messages[-1]["content"] if self.messages else "No output"
        if isinstance(final_msg, list):
            text_blocks = [b.text for b in final_msg if hasattr(b, 'text')]
            final_text = "\n".join(text_blocks)
        else:
            final_text = str(final_msg)

        return final_text, self.metrics

    async def _execute_tool(self, tool_name: str, args: dict) -> str:
        """Unified tool dispatch."""
        
        if tool_name == "navigate":
            return await self.browser_tools.navigate(args["url"])
        
        elif tool_name == "get_perception":
            return await self.browser_tools.get_perception()

        elif tool_name == "click":
            return await self.browser_tools.click(
                element_id=args.get("element_id"),
                target=args.get("target")
            )
        
        elif tool_name == "batch_click":
            return await self.browser_tools.batch_click(args["element_ids"])
        
        elif tool_name == "type_text":
            return await self.browser_tools.type_text(
                element_id=args.get("element_id"),
                target=args.get("target"),
                text=args.get("text", "")
            )
        
        elif tool_name == "extract_content":
            return await self.browser_tools.extract_content(
                args["instruction"],
                args.get("schema", "")
            )
        
        elif tool_name == "scroll":
            return await self.browser_tools.scroll(
                args.get("direction", "down"),
                args.get("amount", 1)
            )
        
        elif tool_name == "wait":
            return await self.browser_tools.wait(
                args.get("mode", "time"),
                str(args["value"])
            )
        
        elif tool_name == "perform_keyboard_action":
            return await self.browser_tools.perform_keyboard_action(args["key"])

        elif tool_name == "google_search":
            return await self.browser_tools.google_search(args["query"])

        elif tool_name == "scan_page":
            return await self.browser_tools.scan_page(args.get("max_scrolls", 3))

        elif tool_name == "save_memory":
            key, val = args["key"], args["value"]
            self.memory_store[key] = val
            return f"Saved: {key}={val}"

        elif tool_name == "go_back":
            return await self.browser_tools.go_back()

        elif tool_name == "close_popups":
            return await self.browser_tools.close_popups()

        elif tool_name == "get_page_status":
            return await self.browser_tools.get_page_status()

        elif tool_name == "click_sequence":
            return await self.browser_tools.click_sequence(args.get("element_ids", []))
        
        else:
            return f"Unknown tool: {tool_name}"
