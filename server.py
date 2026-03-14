import asyncio
import os
import sys
from typing import Optional
from anthropic import Anthropic
from dotenv import load_dotenv
from colorama import Fore, Style, init as colorama_init # Import colorama init

from config.system_prompts import get_main_prompt
from tools.browser_tools import BrowserToolsWrapper
from tools.dom_subagent import DOMSubAgent
from tools.definitions import get_agent_tools
from utils.mcp_client import mcp_session
from utils.logger import AgentLogger
from utils.security import security_middleware

# Initialize colorama
colorama_init()

load_dotenv()
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY")

if not ANTHROPIC_API_KEY:
    print(f"{Fore.RED}Error: ANTHROPIC_API_KEY not found in environment variables.{Style.RESET_ALL}")
    print("Please create a .env file with your API key.")
    # For dev purposes, maybe prompt? But better to fail safe.

class BrowserAgent:
    """Main orchestrator for the autonomous browser agent."""
    
    def __init__(self, task: str, interactive: bool = True):
        self.task = task
        self.interactive = interactive
        if not ANTHROPIC_API_KEY:
             raise ValueError("API Key missing")
        self.client = Anthropic(api_key=ANTHROPIC_API_KEY)
        self.model = os.getenv("ANTHROPIC_MODEL", "claude-3-5-sonnet-20241022")
        self.messages = []
        self.mcp_client = None
        self.browser_tools = None
        self.dom_agent = DOMSubAgent(ANTHROPIC_API_KEY)
        self.step_count = 0
        self.max_steps = 100
        self.consecutive_errors = 0
        self.context_cache = {}
        # Telemetry
        self.metrics = {
            "input_tokens": 0,
            "output_tokens": 0,
            "tool_calls": 0,
            "tool_errors": 0,
            "start_time": 0,
            "duration": 0
        }
        self.memory_store = {} # Persistent scratchpad

    async def run(self):
        """Main ReAct loop: Thought -> Action -> Observation."""
        
        # Dynamic planning
        self.max_steps = 70 # Fixed budget for speed
        
        import time
        self.metrics["start_time"] = time.time()
        
        async with mcp_session() as mcp_client:
            self.mcp_client = mcp_client
            api_key = os.environ.get("ANTHROPIC_API_KEY", "")
            self.browser_tools = BrowserToolsWrapper(mcp_client, api_key)
            
            # Initial system message
            base_prompt = get_main_prompt(self.task)
            
            # Memory Injection
            memory_block = "\n[MEMORY SCRATCHPAD]\n" + "\n".join([f"{k}: {v}" for k,v in self.memory_store.items()]) if self.memory_store else ""
            system_prompt = base_prompt + memory_block
            
            # Add user task
            self.messages.append({
                "role": "user",
                "content": f"Task: {self.task}"
            })
            
            # ReAct loop
            while self.step_count < self.max_steps:
                # Check budget
                if self.step_count >= self.max_steps:
                    print(f"\n{Fore.YELLOW}⚠️  Step limit ({self.max_steps}) reached.{Style.RESET_ALL}")
                    if self.interactive:
                        user_choice = input(f"Continue for 10 more steps? (y/n) [y]: ") or "y"
                    else:
                        print("Non-interactive mode: stopping execution.")
                        user_choice = "n"

                    if user_choice.lower() == 'y':
                        self.max_steps += 10
                        print(f"🔄 Budget extended to {self.max_steps} steps.")
                    else:
                        print("🛑 Stopping execution.")
                        break
                
                self.step_count += 1
                print(f"\n{Fore.CYAN}[THOUGHT] Step {self.step_count}/{self.max_steps} thinking...{Style.RESET_ALL}")
                
                try:
                    response = self.client.messages.create(
                        model=self.model,
                        max_tokens=400,
                        system=system_prompt,
                        messages=self.messages,
                        tools=get_agent_tools()
                    )
                    
                    # Track usage
                    if hasattr(response, 'usage'):
                        self.metrics["input_tokens"] += response.usage.input_tokens
                        self.metrics["output_tokens"] += response.usage.output_tokens

                except Exception as e:
                    error_msg = str(e)
                    if "429" in error_msg or "529" in error_msg:
                        print(f"⚠️ API Rate Limit/Overload hit. Waiting 20s before retry... Error: {error_msg}")
                        import time
                        time.sleep(20)
                        self.step_count -= 1 # Don't count this failed step
                        continue
                    else:
                        AgentLogger.error(f"LLM Error: {e}")
                        break
                
                # 2. Parse response (text + tool use)
                self.messages.append({"role": "assistant", "content": response.content})
                
                # Log the thought
                for block in response.content:
                    if hasattr(block, 'text'):
                        if '<thought>' in block.text:
                            # Extract thought content
                            try:
                                thought = block.text.split('<thought>')[1].split('</thought>')[0].strip()
                                AgentLogger.thought(thought)
                            except:
                                AgentLogger.thought(block.text)
                        else:
                             # If no tags, just log text
                             AgentLogger.thought(block.text)
                
                # 3. Handle tool calls
                tool_results = []
                # Check stop reason
                if response.stop_reason == "end_turn" and not any(block.type == "tool_use" for block in response.content):
                     print(f"\n{Fore.GREEN}FINAL RESULT:{Style.RESET_ALL} Task finished.")
                     break
                
                if self.consecutive_errors >= 3:
                     print(f"\n{Fore.RED}🛑 HALT: {self.consecutive_errors} consecutive errors detected. Self-correcting...{Style.RESET_ALL}")
                     # Force a perception refresh
                     self.messages.append({"role": "user", "content": "Too many errors. I will call get_perception to re-align."})
                     self.consecutive_errors = 0 

                for block in response.content:
                    if block.type == "tool_use":
                        tool_name = block.name.strip()
                        tool_args = block.input
                        # AgentLogger.tool_call(tool_name, tool_args) - REMOVED DUPLICATE LOGGING

                        
                        # --- SECURITY GATE (Senior Architect Pattern) ---
                        # Intercept destructive actions for Human-in-the-Loop confirmation
                        destructive_keywords = ["delete", "remove", "checkout", "buy", "pay", "order", "clear"]
                        is_destructive = False
                        
                        if tool_name == "perform_batch_action":
                            target = tool_args.get("target_text", "").lower()
                            if any(kw in target for kw in destructive_keywords):
                                is_destructive = True
                        elif tool_name == "find_and_click_by_text":
                            target = tool_args.get("text", "").lower()
                            if any(kw in target for kw in destructive_keywords):
                                is_destructive = True
                                
                        if is_destructive:
                            print(f"\n✋ \033[91mSECURITY HALT: Agent wants to execute destructive action: {tool_name}({tool_args})\033[0m")
                            if self.interactive:
                                user_input = input("⚠️  Confirm execution? (y/n): ")
                                if user_input.lower() not in ['y', 'yes', 'д']:
                                    result = "Action DENIED by user security gate."
                                    AgentLogger.observation(result)
                                    tool_results.append({
                                        "type": "tool_result",
                                        "tool_use_id": block.id,
                                        "content": result
                                    })
                                    continue # Skip execution
                            else:
                                print(f"Non-interactive mode: Automatically DENYING destructive action: {tool_name}")
                                result = "Action DENIED: Non-interactive mode prevents destructive actions."
                                AgentLogger.observation(result)
                                tool_results.append({
                                    "type": "tool_result",
                                    "tool_use_id": block.id,
                                    "content": result
                                })
                                continue

                        # ------------------------------------------------
                        
                        self.metrics["tool_calls"] += 1
                        
                        # Security check
                        checked_args = security_middleware(tool_name, tool_args)
                        if checked_args is None:
                            # User denied
                            tool_results.append({
                                "type": "tool_result",
                                "tool_use_id": block.id,
                                "content": "User denied the action"
                            })
                            continue
                        
                        # Execute tool
                        AgentLogger.action(tool_name, tool_args)
                        
                        try:
                            result = ""
                            # --- Unified Tool Dispatch ---
                            if tool_name == "navigate":
                                result = await self.browser_tools.navigate(checked_args["url"])
                            
                            elif tool_name == "get_perception":
                                result = await self.browser_tools.get_perception()

                            elif tool_name == "click":
                                element_id = checked_args.get("element_id")
                                target = checked_args.get("target")
                                result = await self.browser_tools.click(element_id=element_id, target=target)
                            
                            elif tool_name == "type_text":
                                element_id = checked_args.get("element_id")
                                target = checked_args.get("target")
                                text = checked_args.get("text", "")
                                result = await self.browser_tools.type_text(element_id=element_id, target=target, text=text)
                            
                            elif tool_name == "extract_content":
                                result = await self.browser_tools.extract_content(
                                    checked_args["instruction"],
                                    checked_args.get("schema", "")
                                )
                            
                            elif tool_name == "scroll":
                                result = await self.browser_tools.scroll(
                                    checked_args.get("direction", "down"),
                                    checked_args.get("amount", 1)
                                )
                            
                            elif tool_name == "wait":
                                result = await self.browser_tools.wait(
                                    checked_args.get("mode", "time"),
                                    str(checked_args["value"])
                                )
                            
                            elif tool_name == "get_page_status":
                                result = await self.browser_tools.get_page_status(
                                    checked_args.get("include_screenshot", True)
                                )
                            
                            elif tool_name == "perform_keyboard_action":
                                result = await self.browser_tools.perform_keyboard_action(checked_args["key"])

                            # --- Phase 3 Tools ---
                            elif tool_name == "google_search":
                                result = await self.browser_tools.google_search(checked_args["query"])

                            elif tool_name == "scan_page":
                                result = await self.browser_tools.scan_page(checked_args.get("max_scrolls", 3))

                            elif tool_name == "save_memory":
                                key = checked_args["key"]
                                val = checked_args["value"]
                                self.memory_store[key] = val
                                result = f"Saved to memory: {key}={val}"
                                # Re-inject memory for next turn
                                memory_block = "\n[MEMORY SCRATCHPAD]\n" + "\n".join([f"{k}: {v}" for k,v in self.memory_store.items()])
                                system_prompt = get_main_prompt(self.task) + memory_block
                            
                            else:
                                print(f"DEBUG: Unknown tool raw='{tool_name}'")
                                result = f"Unknown tool: {tool_name}"
                            
                            AgentLogger.observation(result[:200] if isinstance(result, str) else str(result)[:200])
                            
                            tool_results.append({
                                "type": "tool_result",
                                "tool_use_id": block.id,
                                "content": result
                            })
                            
                            # Success: reset error counter
                            if "error" not in str(result).lower():
                                self.consecutive_errors = 0
                            else:
                                self.consecutive_errors += 1
                        
                        except Exception as e:
                            AgentLogger.error(f"Tool execution failed: {str(e)}")
                            self.metrics["tool_errors"] += 1
                            tool_results.append({
                                "type": "tool_result",
                                "tool_use_id": block.id,
                                "content": f"Error: {str(e)}"
                            })
                            self.consecutive_errors += 1
                
                # 4. Add tool results to messages
                if tool_results:
                    self.messages.append({
                        "role": "user",
                        "content": tool_results
                    })
                
            
            if self.step_count >= self.max_steps:
                AgentLogger.error(f"Max steps ({self.max_steps}) reached. Task may be incomplete.")
        
        # Calculate duration
        self.metrics["duration"] = time.time() - self.metrics["start_time"]
        
        # Return history and last message for evaluation
        final_msg = self.messages[-1]["content"] if self.messages else "No output"
        # If final msg is a list (blocks), extract text
        if isinstance(final_msg, list):
             text_blocks = [b.text for b in final_msg if hasattr(b, 'text')]
             final_text = "\n".join(text_blocks)
        else:
            final_text = str(final_msg)

        self._print_final_report(final_text)
        
        return final_text, self.messages, self.metrics

    def _print_final_report(self, final_output: str):
        """Prints metrics and saves transcript (Stage 2 & 3)."""
        print(f"\n{Fore.GREEN}{'='*40}")
        print(f"📊 STAGE 2: METRICS & ANALYSIS")
        print(f"{'='*40}{Style.RESET_ALL}")
        
        # 1. Cost & Efficiency
        input_cost = (self.metrics["input_tokens"] / 1_000_000) * 3.00 # $3/1M (Sonnet)
        output_cost = (self.metrics["output_tokens"] / 1_000_000) * 15.00 # $15/1M
        total_cost = input_cost + output_cost
        
        print(f"⏱️  Duration:     {self.metrics['duration']:.2f}s")
        print(f"👣 Steps Taken:  {self.step_count} / {self.max_steps}")
        print(f"🛠️  Tool Calls:   {self.metrics['tool_calls']} (Errors: {self.metrics['tool_errors']})")
        print(f"💰 Token Usage:  In: {self.metrics['input_tokens']} | Out: {self.metrics['output_tokens']}")
        print(f"💲 Est. Cost:    ${total_cost:.4f}")
        
        # 2. Error Rate Analysis
        if self.metrics["tool_calls"] > 0:
            error_rate = (self.metrics["tool_errors"] / self.metrics["tool_calls"]) * 100
            color = Fore.GREEN if error_rate < 10 else Fore.RED
            print(f"⚠️ Error Rate:   {color}{error_rate:.1f}%{Style.RESET_ALL}")
        
        # Log to transcript
        AgentLogger.metrics({
            "duration": self.metrics['duration'],
            "steps": self.step_count,
            "max_steps": self.max_steps,
            "tool_calls": self.metrics['tool_calls'],
            "tool_errors": self.metrics['tool_errors'],
            "input_tokens": self.metrics['input_tokens'],
            "output_tokens": self.metrics['output_tokens'],
            "estimated_cost": total_cost
        })

        
        print(f"\n{Fore.CYAN}🏁 Final Result:{Style.RESET_ALL}")
        print(final_output[:500] + "..." if len(final_output) > 500 else final_output)
        
        # 3. Stage 3: Optimization Transcript
        AgentLogger.save_transcript()


async def main():
    """Entry point."""
    print("Welcome to Autonomous Browser Agent (MCP + Claude)")
    
    # Check for API Key
    if not os.getenv("ANTHROPIC_API_KEY"):
         print("Please set ANTHROPIC_API_KEY in .env file.")
         return

    # Example task
    if len(sys.argv) > 1:
        task = " ".join(sys.argv[1:])
    else:
        task = input("Enter your task: ").strip()
    
    if not task:
        print("No task provided. Exiting.")
        return
    
    agent = BrowserAgent(task)
    try:
        await agent.run()
    except KeyboardInterrupt:
        print(f"\n{Fore.YELLOW}🛑 Execution interrupted by user.{Style.RESET_ALL}")
    finally:
        # Ensure transcript is saved regardless of how it ended
        AgentLogger.save_transcript()


if __name__ == "__main__":
    asyncio.run(main())
