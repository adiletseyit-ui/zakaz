import requests
import argparse
import sys
import json
import time

SERVER_URL = "http://localhost:8000"

def send_cmd(endpoint, params=None, endpoint_override=None):
    try:
        url = f"{SERVER_URL}{endpoint_override}" if endpoint_override else f"{SERVER_URL}/cmd/{endpoint}"
        
        # /agent/run expects JSON body, /cmd/... expects params? 
        # server.py defines TaskRequest as Pydantic model so it needs JSON body
        if endpoint == "run":
             resp = requests.post(url, json=params)
        else:
             resp = requests.post(url, params=params)
             
        resp.raise_for_status()
        return resp.json()
    except requests.exceptions.ConnectionError:
        print("❌ Could not connect to Agent Daemon.")
        print("   Run 'python server.py' in a separate terminal first.")
        sys.exit(1)
    except Exception as e:
        print(f"❌ Error: {e}")
        if 'resp' in locals():
            print(f"Server response: {resp.text}")
        sys.exit(1)

def main():
    parser = argparse.ArgumentParser(description="Browser Agent CLI Client")
    subparsers = parser.add_subparsers(dest="command", help="Command to execute")

    # Navigate
    nav_parser = subparsers.add_parser("open", help="Open a URL")
    nav_parser.add_argument("url", help="URL to navigate to")

    # Click
    click_parser = subparsers.add_parser("click", help="Click an element (@eID)")
    click_parser.add_argument("element_id", help="Element ID (e.g., e1, @e12)")

    # Perception
    subparsers.add_parser("look", help="Refresh perception (Accessibility Tree)")

    # Run Task (Autonomous)
    run_parser = subparsers.add_parser("run", help="Run an autonomous task")
    run_parser.add_argument("task", help="The task description (e.g. 'Find jobs')")

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        return

    start_time = time.time()
    
    if args.command == "open":
        print(f"🌐 Navigating to {args.url}...")
        res = send_cmd("navigate", {"url": args.url})
        print(f"✅ {res['result']}")

    elif args.command == "click":
        eid = args.element_id.replace("@", "")
        print(f"🖱️ Clicking @{eid}...")
        res = send_cmd("click", {"element_id": eid})
        print(f"✅ {res['result']}")

    elif args.command == "look":
        print(f"👀 Scanning page...")
        res = send_cmd("perception")
        tree = res['result'].split("Accessibility Tree:\n")[1] if "Accessibility Tree:" in res['result'] else res['result']
        print("\n=== PERCEPTION TREE ===")
        print(tree)
        print("=======================")

    elif args.command == "run":
        print(f"🤖 sending task to Daemon: '{args.task}'")
        res = send_cmd("run", {"task": args.task}, endpoint_override="/agent/run") 
        print(f"✅ {res['message']}")
        print("   (Watch execution in debug.html or server logs)")

    duration = time.time() - start_time
    print(f"\n✨ Done in {duration:.2f}s")

if __name__ == "__main__":
    main()
