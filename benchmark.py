import asyncio
import os
import shutil
import sys
import traceback
from contextlib import asynccontextmanager, AsyncExitStack
from utils.logger import AgentLogger

# New imports based on installed mcp version
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

class MCPBrowserClient:
    """
    Manages connection to @modelcontextprotocol/server-puppeteer via stdio.
    Handles tool invocation and session lifecycle using modern MCP SDK.
    """
    
    def __init__(self):
        self.session: ClientSession | None = None
        self.exit_stack = AsyncExitStack()
        
    async def connect(self):
        """Initialize MCP server connection."""
        # Build environment variables for visible browser
        server_env = os.environ.copy()
        # Ensure we use the values from .env if loaded, or defaults
        if "PUPPETEER_HEADLESS" not in server_env:
            server_env["PUPPETEER_HEADLESS"] = "false"
        if "PUPPETEER_SLOW_MO" not in server_env:
            server_env["PUPPETEER_SLOW_MO"] = "50"
        
        # Explicit path for Windows to avoid "Could not find Chrome"
        chrome_path = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
        if os.path.exists(chrome_path):
            server_env["PUPPETEER_EXECUTABLE_PATH"] = chrome_path
        
        # Determine npx command based on OS
        npx_cmd = "npx.cmd" if os.name == "nt" else "npx"
        
        # Check if npx is available
        if not shutil.which(npx_cmd) and not shutil.which("npx"):
             raise RuntimeError("npx not found in PATH. Please install Node.js and ensure npx is available.")

        # Configure MCP server parameters
        server_params = StdioServerParameters(
            command=npx_cmd,
            args=["-y", "@modelcontextprotocol/server-puppeteer"],
            env=server_env
        )
        
        try:
            # Use AsyncExitStack to manage the context managers manually
            # 1. Start the STDIO client transport
            read, write = await self.exit_stack.enter_async_context(stdio_client(server_params))
            
            # 2. Start the Client Session
            self.session = await self.exit_stack.enter_async_context(ClientSession(read, write))
            
            # 3. Initialize the session
            await self.session.initialize()
            
            # List available tools from server
            tools = await self.session.list_tools()
            print(f"✅ Connected to MCP Server. Available tools: {len(tools.tools)}")
            return tools
            
        except Exception as e:
            print(f"❌ Failed to connect to MCP server: {e}")
            await self.disconnect()
            raise
    
    async def call_tool(self, tool_name: str, **kwargs) -> str:
        """
        Safely invoke a tool with error handling.
        """
        if not self.session:
            raise RuntimeError("MCP session not initialized. Call connect() first.")
        
        try:
            # New SDK call_tool signature usually expects arguments as keyword arg or dictionary?
            # Signature: call_tool(name: str, arguments: dict | None = None)
            # Signature: call_tool(name: str, arguments: dict | None = None)
            # Add 60s timeout to prevent infinite hangs
            result = await asyncio.wait_for(
                self.session.call_tool(tool_name, arguments=kwargs),
                timeout=60.0
            )
            
            # The result structure depends on mcp version. 
            # Usually result.content is a list of content objects (TextContent, ImageContent, etc)
            if hasattr(result, 'content') and result.content:
                # Extract text from all text content blocks
                text_parts = []
                for content in result.content:
                    if hasattr(content, 'text'):
                        text_parts.append(content.text)
                    elif hasattr(content, 'data'):
                        # Handle images or other data? For now acts as string.
                        text_parts.append(f"[Binary Data: {content.mimeType}]")
                    else:
                        text_parts.append(str(content))
                return "\n".join(text_parts)
            else:
                return "No result content"
                
        except Exception as e:
            # Log the full stack trace to the transcript via AgentLogger
            full_trace = traceback.format_exc()
            AgentLogger.system_error(full_trace)
            print(f"❌ Tool execution failed: {e}\n{full_trace}")
            raise RuntimeError(f"Tool {tool_name} failed: {str(e)}")
    
    async def disconnect(self):
        """Gracefully close MCP session."""
        try:
            # Give a small delay to let pending operations complete
            await asyncio.sleep(0.1)
            await self.exit_stack.aclose()
            print("🔴 MCP session closed")
        except asyncio.CancelledError:
            print("🔴 MCP session cancelled")
        except RuntimeError as e:
            # Ignore cancel scope errors on shutdown
            if "cancel scope" in str(e).lower():
                print("🔴 MCP session closed (with cancel)")
            else:
                print(f"Error during disconnect: {e}")
        except Exception as e:
            print(f"Error during disconnect: {e}")


@asynccontextmanager
async def mcp_session():
    """Context manager for MCP client. Usage: async with mcp_session() as client:"""
    client = MCPBrowserClient()
    try:
        await client.connect()
        yield client
    finally:
        await client.disconnect()
