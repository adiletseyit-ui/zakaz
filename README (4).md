import asyncio
import json
import os
import sys
from typing import List, Dict, Any
from colorama import Fore, Style, init

# Add current directory to path so we can import main
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from main import BrowserAgent
from anthropic import Anthropic
from dotenv import load_dotenv

load_dotenv()
init()

# LLM Client for Judging
judge_client = Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))
JUDGE_MODEL = "claude-3-5-sonnet-20240620"

def evaluate_with_llm(task_prompt: str, criteria: str, agent_response: str) -> bool:
    """Uses Claude to judge if the agent's response meets the criteria."""
    print(f"{Fore.CYAN}⚖️  Asking LLM Judge...{Style.RESET_ALL}")
    
    prompt = f"""
    You are an impartial judge evaluating an AI agent's performance.
    
    Original Task: "{task_prompt}"
    Success Criteria: "{criteria}"
    
    Agent's Final Response:
    "{agent_response}"
    
    Does the agent's response satisfactorily meet the success criteria? 
    Focus on accuracy and correctness. Ignore formatting differences.
    
    Return ONLY 'PASS' or 'FAIL' followed by a brief 1-sentence explanation.
    Example: PASS - The agent correctly identified the date.
    """
    
    try:
        message = judge_client.messages.create(
            model=JUDGE_MODEL,
            max_tokens=100,
            messages=[{"role": "user", "content": prompt}]
        )
        response_text = message.content[0].text.strip()
        print(f"👨‍⚖️  Judge Verdict: {response_text}")
        return response_text.startswith("PASS")
    except Exception as e:
        if "credit balance is too low" in str(e):
             print(f"{Fore.RED}critical: Insufficient API Credits to run Judge.{Style.RESET_ALL}")
        else:
             print(f"Judge Error: {e}")
        return False

async def run_benchmark():
    print(f"{Fore.YELLOW}🚀 Starting Browser Agent Benchmark (Senior Architect Edition){Style.RESET_ALL}\n")
    
    # Load tasks
    with open("evals/tasks.json", "r", encoding="utf-8") as f:
        tasks = json.load(f)
    
    results = []
    
    for task in tasks:
        print(f"--------------------------------------------------")
        print(f"📝 Running Task: {Style.BRIGHT}{task['name']}{Style.RESET_ALL}")
        print(f"ℹ️  Prompt: {task['prompt']}")
        print(f"--------------------------------------------------")
        
        # Initialize Agent
        try:
            agent = BrowserAgent(task['prompt'])
            
            # Run Agent - Now returns metrics tuple
            final_text, history, metrics = await agent.run()
            
            # Evaluation Logic
            passed = False
            note = ""
            
            if task['eval_type'] == 'string_match':
                expected = task.get('expected_substrings', [])
                found_all = True
                for s in expected:
                    if s.lower() not in final_text.lower():
                        found_all = False
                        note = f"Missing: '{s}'"
                        break
                passed = found_all
                if passed: note = "All keywords found."
                
            elif task['eval_type'] == 'llm_judge':
                passed = evaluate_with_llm(task['prompt'], task['criteria'], final_text)
                note = "Judged by Claude"
            
            # Calculate approx cost (Sonnet 3.5 prices: $3/1M in, $15/1M out)
            input_cost = (metrics['input_tokens'] / 1_000_000) * 3.00
            output_cost = (metrics['output_tokens'] / 1_000_000) * 15.00
            total_cost = input_cost + output_cost
            
            print(f"\n📊 {Fore.CYAN}Telemetry:{Style.RESET_ALL}")
            print(f"   ⏱️  Time: {metrics['duration']:.2f}s")
            print(f"   👣 Steps: {metrics['tool_calls']}")
            print(f"   ⚠️ Errors: {metrics['tool_errors']}")
            print(f"   🪙 Tokens: {metrics['input_tokens']} in / {metrics['output_tokens']} out")
            print(f"   💸 Approx Cost: ${total_cost:.4f}")
            
            status = f"{Fore.GREEN}PASS{Style.RESET_ALL}" if passed else f"{Fore.RED}FAIL{Style.RESET_ALL}"
            print(f"Evaluation Result: {status} ({note})")
            
            # Save Transcript for Meta-Optimization (Agent-Driven Debugging)
            log_dir = "logs"
            os.makedirs(log_dir, exist_ok=True)
            safe_name = task['name'].replace(" ", "_").lower()
            log_file = os.path.join(log_dir, f"transcript_{safe_name}.json")
            
            transcript_data = {
                "task": task['name'],
                "status": "PASS" if passed else "FAIL",
                "metrics": metrics,
                "history": history
            }
            
            with open(log_file, "w", encoding="utf-8") as f:
                json.dump(transcript_data, f, indent=2, default=str)
            print(f"📝 Transcript saved to {log_file}")
            
            results.append({
                "task": task['name'],
                "passed": passed,
                "note": note,
                "metrics": metrics,
                "cost": total_cost,
                "response": final_text[:50] + "..."
            })
            
        except Exception as e:
            print(f"{Fore.RED}❌ detailed error: {e}{Style.RESET_ALL}")
            # Fallback for error case
            results.append({
                "task": task['name'],
                "passed": False,
                "note": f"Exception: {str(e)}",
                "metrics": {"duration":0, "tool_calls":0, "tool_errors":0},
                "cost": 0.0,
                "response": "N/A"
            })
            
        print("\n\n")

    # Final "Boardroom Ready" Report
    print(f"{Fore.MAGENTA}================ ARCHITECT REPORT ================{Style.RESET_ALL}")
    passed_count = sum(1 for r in results if r['passed'])
    total = len(results)
    
    print(f"{'TASK NAME':<30} | {'STATUS':<6} | {'TIME':<6} | {'STEPS':<5} | {'COST':<8}")
    print("-" * 75)
    
    for r in results:
        status_icon = "✅ PASS" if r['passed'] else "❌ FAIL"
        m = r['metrics']
        time_str = f"{m['duration']:.1f}s"
        cost_str = f"${r['cost']:.4f}"
        print(f"{r['task'][:30]:<30} | {status_icon:<6} | {time_str:<6} | {m['tool_calls']:<5} | {cost_str:<8}")
        
    print("-" * 75)
    print(f"Final Score: {passed_count}/{total}")
    print("==================================================")


if __name__ == "__main__":
    asyncio.run(run_benchmark())
