from typing import Callable

DANGEROUS_SELECTORS = [
    "delete", "remove", "trash", "discard", "spam", # Deletion and Spam
    "submit", "pay", "charge", "confirm_payment", "checkout", "buy",  # Payment
    "logout", "sign_out",  # Account actions
    "apply", "respond", "send_application", # Job applications
    "batch" # Catch consolidated tools
]

def should_require_confirmation(tool_name: str, selector: str = "", tool_args: dict = {}) -> bool:
    """Determine if an action requires user confirmation."""
    
    # 1. Batch Actions are ALWAYS high-risk unless specified safe
    if tool_name == "perform_batch_action":
        action = tool_args.get("action", "click")
        # Reading is safe, clicking/typing requires check
        if action in ["click", "type", "delete"]:
            return True
            
    # 2. Clicking dangerous selectors
    if tool_name == "click_element":
        selector_lower = selector.lower()
        return any(danger in selector_lower for danger in DANGEROUS_SELECTORS)
        
    return False

def request_user_confirmation(action_description: str) -> bool:
    """
    Ask user to confirm a dangerous action.
    
    Args:
        action_description: What action is being attempted
        
    Returns:
        True if user confirms (types 'y'), False otherwise
    """
    print("\n" + "=" * 60)
    print("⚠️  SECURITY CONFIRMATION REQUIRED")
    print("=" * 60)
    print(f"Action: {action_description}")
    print("\nThis action cannot be undone.")
    response = input("Proceed? (y/n): ").strip().lower()
    print("=" * 60 + "\n")
    
    return response == 'y'

def security_middleware(tool_name: str, tool_args: dict) -> dict | None:
    """
    Middleware that intercepts tool calls and checks for dangerous operations.
    
    Returns:
        Modified tool_args if approved, None if denied
    """
    selector = tool_args.get("selector", "")
    target = tool_args.get("target_text", "")
    desc = f"{tool_name} on '{selector if selector else target}'"
    
    if should_require_confirmation(tool_name, selector, tool_args):
        confirmed = request_user_confirmation(desc)
        if not confirmed:
            print("❌ Action cancelled by user")
            # Return a special flag or None that main.py can handle
            return None
    
    return tool_args
