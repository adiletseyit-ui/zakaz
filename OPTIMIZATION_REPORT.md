import asyncio
import json
import os
import time
from typing import List, Dict, Any
from colorama import Fore, Style, init
from dotenv import load_dotenv

# Initialize colorama and load env vars
init()
load_dotenv()

# Project Imports
from utils.mcp_client import mcp_session
from tools.browser_tools import BrowserToolsWrapper
from tools.definitions import get_agent_tools
from anthropic import Anthropic

# Configuration
TASK_FILE = "task.json"
REPORT_DIR = "benchmarks"
os.makedirs(REPORT_DIR, exist_ok=True)

class BenchmarkRunner:
    def __init__(self):
        self.api_key = os.getenv("ANTHROPIC_API_KEY")
        if not self.api_key:
            raise ValueError("ANTHROPIC_API_KEY not found in environment")
        self.client = Anthropic(api_key=self.api_key)
        self.model = "claude-haiku-4-5-20251001" # User specified model
        self.judge_model = "claude-3-haiku-20240307" # Cheaper model for judging

    async def run_agent(self, prompt: str, tools_wrapper: BrowserToolsWrapper) -> str:
        """
        Minimal ReAct Loop for the benchmark. 
        Replicates the logic of main.py but focused on a single result.
        """
        messages = [{"role": "user", "content": prompt}]
        tools_schema = get_agent_tools()
        
        # Max steps to prevent infinite loops during tests
        MAX_STEPS = 30 
        consecutive_errors = 0
        
        print(f"\n{Fore.CYAN}🤖 Agent thinking...{Style.RESET_ALL}")
        
        for step in range(MAX_STEPS):
            if consecutive_errors >= 3:
                msg = "Halt: 3 consecutive errors. Re-evaluating state..."
                print(f"{Fore.RED}{msg}{Style.RESET_ALL}")
                messages.append({"role": "user", "content": "Too many errors. Refresh your view using get_perception."})
                consecutive_errors = 0

            # 1. Get Model Response
            response = self.client.messages.create(
                model=self.model,
                max_tokens=1024,
                system=(
                    "You are a precise browser automation agent. \n"
                    "PERCEPTION: ALWAYS call 'get_perception' before any click/type to see element IDs.\n"
                    "INTERACTION: FAVOUR 'click(element_id=X)' and 'type_text(element_id=X, text=...)'.\n"
                    "RECOVERY: If an ID disappears, call 'get_perception' again. Do not guess selectors.\n"
                    "Done? Output final answer inside <answer> tags."
                ),
                messages=messages,
                tools=tools_schema
            )
            
            # 2. Check for Tool Use
            if response.stop_reason == "tool_use":
                tool_results = []
                for block in response.content:
                    if block.type == "tool_use":
                        tool_name = block.name
                        tool_args = block.input
                        print(f"{Fore.BLUE}🔧 Tool: {tool_name}{Style.RESET_ALL} {str(tool_args)[:50]}...")
                        
                        # Execute Tool
                        try:
                            # Dynamic dispatch to wrapper methods
                            if hasattr(tools_wrapper, tool_name):
                                func = getattr(tools_wrapper, tool_name)
                                result = await func(**tool_args)
                            else:
                                result = f"Error: Tool {tool_name} not found in wrapper."
                        except Exception as e:
                            result = f"Error executing {tool_name}: {str(e)}"
                            
                        # Error tracking
                        if "error" in str(result).lower():
                            consecutive_errors += 1
                        else:
                            consecutive_errors = 0

                        tool_results.append({
                            "type": "tool_result",
                            "tool_use_id": block.id,
                            "content": str(result)
                        })
                
                # Append assistant message and tool results to history
                messages.append({"role": "assistant", "content": response.content})
                messages.append({
                    "role": "user",
                    "content": tool_results
                })
            
            else:
                # 3. Final Answer
                final_text = response.content[0].text
                messages.append({"role": "assistant", "content": final_text})
                
                # Check for <answer> tag
                if "<answer>" in final_text:
                    return final_text.split("<answer>")[1].split("</answer>")[0].strip()
                return final_text

        return "Error: Max steps reached without final answer."

    def evaluate_result(self, task: Dict, actual_output: str) -> bool:
        """Evaluates the agent's output based on the task type."""
        print(f"{Fore.YELLOW}⚖️  Evaluating...{Style.RESET_ALL}")
        
        if task["eval_type"] == "string_match":
            for substring in task["expected_substrings"]:
                if substring.lower() in actual_output.lower():
                    return True
            return False

        elif task["eval_type"] == "llm_judge":
            # Ask another LLM to judge the response
            judge_prompt = f"""
            You are an impartial judge. 
            
            Task: {task['prompt']}
            Criteria: {task['criteria']}
            
            Actual Agent Output: "{actual_output}"
            
            Does the Actual Output meet the Criteria? Reply ONLY with 'YES' or 'NO'.
            """
            try:
                response = self.client.messages.create(
                    model=self.judge_model,
                    max_tokens=10,
                    messages=[{"role": "user", "content": judge_prompt}]
                )
                verdict = response.content[0].text.strip().upper()
                return "YES" in verdict
            except Exception as e:
                 print(f"Judge error: {e}")
                 return False
            
        return False

    async def run_suite(self, task_file: str = "task.json"):
        """Runs all tasks defined in the specified task file."""
        if not os.path.exists(task_file):
            print(f"{Fore.RED}{task_file} not found!{Style.RESET_ALL}")
            return

        with open(task_file, "r") as f:
            tasks = json.load(f)

        results = []
        
        print(f"{Fore.MAGENTA}🚀 Starting Benchmark Suite: {len(tasks)} tasks from {task_file}{Style.RESET_ALL}")

        # Use the context manager to ensure MCP connection acts like a fixture
        async with mcp_session() as mcp_client:
            # FIXED: Pass API key to tools wrapper
            tools_wrapper = BrowserToolsWrapper(mcp_client, self.api_key)
            
            for task in tasks:
                print(f"\n{Fore.WHITE}{'='*60}{Style.RESET_ALL}")
                print(f"📋 Task: {Style.BRIGHT}{task['name']}{Style.RESET_ALL}")
                print(f"   Prompt: {task['prompt']}")
                
                start_time = time.time()
                try:
                    # Run the agent
                    output = await self.run_agent(task['prompt'], tools_wrapper)
                    
                    # Evaluate
                    passed = self.evaluate_result(task, output)
                    duration = time.time() - start_time
                    
                    status = f"{Fore.GREEN}PASS{Style.RESET_ALL}" if passed else f"{Fore.RED}FAIL{Style.RESET_ALL}"
                    print(f"🏁 Result: {status} ({duration:.2f}s)")
                    print(f"   Output: {output[:100]}...")
                    
                    results.append({
                        "id": task["id"],
                        "name": task["name"],
                        "passed": passed,
                        "duration": duration,
                        "output": output
                    })
                    
                except Exception as e:
                    print(f"{Fore.RED}🔥 CRITICAL ERROR: {e}{Style.RESET_ALL}")
                    results.append({
                        "id": task["id"],
                        "name": task["name"],
                        "passed": False,
                        "error": str(e)
                    })
                except KeyboardInterrupt:
                    print(f"{Fore.YELLOW}⚠️ Task Interrupted by User.{Style.RESET_ALL}")
                    results.append({
                        "id": task["id"],
                        "name": task["name"],
                        "passed": False,
                        "error": "KeyboardInterrupt"
                    })
                    break # Stop further tasks

        # Generate Report
        self.save_report(results)

    def save_report(self, results):
        passed_count = sum(1 for r in results if r.get("passed"))
        total = len(results)
        score = (passed_count / total) * 100 if total > 0 else 0
        
        filename = f"report_{int(time.time())}.json"
        filepath = os.path.join(REPORT_DIR, filename)
        
        report = {
            "timestamp": time.time(),
            "score": score,
            "total": total,
            "passed": passed_count,
            "details": results
        }
        
        with open(filepath, "w") as f:
            json.dump(report, f, indent=2)
            
        print(f"\n{Fore.MAGENTA}{'='*60}{Style.RESET_ALL}")
        print(f"📊 Final Score: {Style.BRIGHT}{score:.1f}%{Style.RESET_ALL} ({passed_count}/{total})")
        print(f"📝 Full report saved to: {filepath}")

if __name__ == "__main__":
    import sys
    task_file = sys.argv[1] if len(sys.argv) > 1 else "task.json"
    runner = BenchmarkRunner()
    asyncio.run(runner.run_suite(task_file))
