# Quick Start: 60-Minute Fast Track

## Pre-Flight Checklist (5 min)

```bash
# Install Node.js (if not already installed)
node --version  # Should be 18+

# Install Python 3.10+
python --version  # Should be 3.10+

# Set API key
export ANTHROPIC_API_KEY="sk-ant-..."
```

---

## Minimal Implementation (Copy-Paste Ready)

### Step 1: Create `requirements.txt`
```txt
anthropic==0.39.0
mcp==0.5.0
python-dotenv==1.0.0
colorama==0.4.6
```

### Step 2: Create `main.py` (Minimal Working Version)

```python
import asyncio
import os
import subprocess
from typing import Optional
from anthropic import Anthropic
from mcp.client.stdio import StdioClientSession, StdioServerParameters

# Initialize
api_key = os.getenv("ANTHROPIC_API_KEY")
client = Anthropic(api_key=api_key)


async def main():
    # 1. Start MCP server (Puppeteer)
    env = os.environ.copy()
    env["PUPPETEER_HEADLESS"] = "false"
    env["PUPPETEER_SLOW_MO"] = "50"
    
    server_params = StdioServerParameters(
        command="npx",
        args=["-y", "@modelcontextprotocol/server-puppeteer"],
        env=env
    )
    
    # 2. Connect to MCP
    session = StdioClientSession(server_params)
    await session.__aenter__()
    
    # 3. Get available tools
    tools_list = await session.list_tools()
    print(f"✅ Connected. Tools: {len(tools_list.tools)}")
    
    # 4. Simple ReAct loop
    messages = []
    task = "Navigate to example.com and take a screenshot"
    
    # First message from user
    messages.append({"role": "user", "content": task})
    
    # Get Claude's response (with tool use)
    response = client.messages.create(
        model="claude-3-5-sonnet-20241022",
        max_tokens=1024,
        messages=messages,
        system="You are a browser automation agent. Use available tools to complete web tasks.",
        tools=[
            {
                "name": "navigate",
                "description": "Navigate to a URL",
                "input_schema": {
                    "type": "object",
                    "properties": {
                        "url": {"type": "string"}
                    },
                    "required": ["url"]
                }
            },
            {
                "name": "take_screenshot",
                "description": "Take a screenshot",
                "input_schema": {
                    "type": "object",
                    "properties": {}
                }
            }
        ]
    )
    
    # 5. Execute tools
    for block in response.content:
        if block.type == "tool_use":
            print(f"🔧 Calling: {block.name}({block.input})")
            result = await session.call_tool(block.name, block.input)
            print(f"✅ Result: {result.content[0].text[:100]}")
    
    # Cleanup
    await session.__aexit__(None, None, None)


if __name__ == "__main__":
    asyncio.run(main())
```

### Step 3: Run It

```bash
export ANTHROPIC_API_KEY="sk-ant-..."
pip install -r requirements.txt
python main.py
```

**Expected Output:**
```
✅ Connected. Tools: 7
🔧 Calling: navigate({'url': 'https://example.com'})
✅ Result: Successfully navigated...
🔧 Calling: take_screenshot({})
✅ Result: Screenshot saved...
```

---

## Production-Grade Version (Modular)

Once the minimal version works, structure it properly:

### File: `utils/mcp_client.py`
```python
import os
from mcp.client.stdio import StdioClientSession, StdioServerParameters


async def create_mcp_session():
    """Factory for MCP client session."""
    env = os.environ.copy()
    env["PUPPETEER_HEADLESS"] = "false"
    env["PUPPETEER_SLOW_MO"] = "50"
    
    params = StdioServerParameters(
        command="npx",
        args=["-y", "@modelcontextprotocol/server-puppeteer"],
        env=env
    )
    
    session = StdioClientSession(params)
    await session.__aenter__()
    return session
```

### File: `tools/dom_subagent.py`
```python
from anthropic import Anthropic


def query_dom(description: str, html_snippet: str) -> str:
    """Find CSS selector using Haiku (cheap sub-agent)."""
    client = Anthropic()
    
    response = client.messages.create(
        model="claude-3-5-haiku-20241022",
        max_tokens=100,
        system="You are a DOM expert. Return ONLY a CSS selector.",
        messages=[{
            "role": "user",
            "content": f"Find: {description}\n\nHTML: {html_snippet[:1000]}"
        }]
    )
    
    return response.content[0].text.strip()
```

### File: `main.py` (Production)
```python
import asyncio
from anthropic import Anthropic
from utils.mcp_client import create_mcp_session
from tools.dom_subagent import query_dom


async def run_agent(task: str):
    """Main ReAct loop."""
    client = Anthropic()
    session = await create_mcp_session()
    
    messages = [{"role": "user", "content": f"Task: {task}"}]
    
    # ReAct loop (simplified)
    for step in range(5):  # Max 5 steps
        response = client.messages.create(
            model="claude-3-5-sonnet-20241022",
            max_tokens=1024,
            messages=messages,
            system="You are a browser automation agent.",
            tools=[
                # ... define tools here ...
            ]
        )
        
        messages.append({"role": "assistant", "content": response.content})
        
        # Process tool calls
        for block in response.content:
            if block.type == "tool_use":
                result = await session.call_tool(block.name, block.input)
                messages.append({
                    "role": "user",
                    "content": [{
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": result.content[0].text
                    }]
                })
        
        # Check if done
        if response.stop_reason == "end_turn":
            break
    
    await session.__aexit__(None, None, None)


if __name__ == "__main__":
    asyncio.run(run_agent("Navigate to example.com"))
```

---

## Most Common Mistakes (Avoid These!)

| ❌ Mistake | ✅ Fix |
|-----------|--------|
| Using headless browser | Set `PUPPETEER_HEADLESS=false` |
| Sending raw HTML to LLM | Use `query_dom()` sub-agent instead |
| Hardcoding Puppeteer code | Use MCP protocol via stdio |
| No error handling | Wrap tool calls in try-except |
| No security checks | Require confirmation for delete/pay actions |
| Infinite loops | Set `max_steps` limit |

---

## Test Commands

```bash
# Test MCP connection
python -c "
import asyncio
from utils.mcp_client import create_mcp_session

async def test():
    session = await create_mcp_session()
    tools = await session.list_tools()
    print(f'Connected! Tools: {len(tools.tools)}')
    await session.__aexit__(None, None, None)

asyncio.run(test())
"

# Test sub-agent
python -c "
from tools.dom_subagent import query_dom

result = query_dom('Login button', '<button id=\"login\">Login</button>')
print(f'Selector: {result}')
"
```

---

## Advanced: Tool Definition (for Sonnet)

Pass to `client.messages.create(..., tools=[...])`:

```python
TOOLS = [
    {
        "name": "navigate",
        "description": "Navigate to a URL in the browser",
        "input_schema": {
            "type": "object",
            "properties": {
                "url": {"type": "string", "description": "URL to navigate to"}
            },
            "required": ["url"]
        }
    },
    {
        "name": "click_element",
        "description": "Click an element by CSS selector",
        "input_schema": {
            "type": "object",
            "properties": {
                "selector": {"type": "string", "description": "CSS selector"}
            },
            "required": ["selector"]
        }
    },
    {
        "name": "type_text",
        "description": "Type text into a form field",
        "input_schema": {
            "type": "object",
            "properties": {
                "selector": {"type": "string"},
                "text": {"type": "string"}
            },
            "required": ["selector", "text"]
        }
    },
    {
        "name": "query_dom",
        "description": "Find an element by natural language description",
        "input_schema": {
            "type": "object",
            "properties": {
                "description": {"type": "string"}
            },
            "required": ["description"]
        }
    },
    {
        "name": "take_screenshot",
        "description": "Take a screenshot of current page",
        "input_schema": {
            "type": "object",
            "properties": {
                "full_page": {"type": "boolean", "default": False}
            }
        }
    },
    {
        "name": "scroll",
        "description": "Scroll the page",
        "input_schema": {
            "type": "object",
            "properties": {
                "direction": {"type": "string", "enum": ["up", "down"]},
                "amount": {"type": "integer"}
            },
            "required": ["direction", "amount"]
        }
    }
]
```

---

## Performance Tips

- **Minimize screenshots**: Take screenshots only when needed, not after every action
- **Use Haiku for sub-agents**: Claude Haiku (fast + cheap) is perfect for DOM parsing
- **Batch operations**: Find multiple elements in one query instead of multiple queries
- **Set max_tokens appropriately**: 1024 for most tasks, 2048 for complex reasoning
- **Cache system prompts**: Don't rebuild prompts on every iteration

---

## Debugging Tips

```python
# Enable detailed logging
import logging
logging.basicConfig(level=logging.DEBUG)

# Print full response
print(response.model_dump_json(indent=2))

# Check what tools are available
for tool in tools_list.tools:
    print(f"Tool: {tool.name}")
    print(f"  Description: {tool.description}")
    print(f"  Input: {tool.input_schema}")
```

---

## One-Liner Tests

```bash
# Test that MCP server starts
npx @modelcontextprotocol/server-puppeteer &

# Test Anthropic API key
curl https://api.anthropic.com/v1/messages \
  -H "x-api-key: $ANTHROPIC_API_KEY" \
  -H "anthropic-version: 2023-06-01" \
  -H "content-type: application/json" \
  -d '{"model":"claude-3-5-sonnet-20241022","max_tokens":100,"messages":[{"role":"user","content":"test"}]}'
```

---

## What's Next?

1. **Minimal version works** → Add logging (utils/logger.py)
2. **Logging working** → Add security layer (utils/security.py)
3. **Security working** → Add resilience (error handling, retries)
4. **Everything works** → Record demo video
5. **Video ready** → Write README with architecture rationale

**Estimated timeline:**
- Minimal version: 20 minutes
- Production structure: 30 minutes  
- Testing & debugging: 10 minutes
- **Total: <1 hour**

You have 2 hours buffer for edge cases. Good luck!

---

**Key Principle:** Get something working first, then refine.

Start with the minimal `main.py`. Get it running. Then split into modules. Don't try to be perfect on the first pass.
