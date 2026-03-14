from utils.mcp_client import MCPBrowserClient
import asyncio
import json
from typing import List
from tools.dom_subagent import DOMSubAgent
import os
import traceback

class BrowserToolsWrapper:
    """
    Unified Browser Tools Wrapper.
    Implements generic 'click', 'extract', 'wait' logic wrapping MCP primitives.
    """
    
    def __init__(self, mcp_client: MCPBrowserClient, api_key: str):
        self.mcp = mcp_client
        self.last_screenshot = None
        # Sub-agent for generic queries
        self.dom_agent = DOMSubAgent(api_key) if api_key else None
        
        # Virtual Ref Manager (New)
        from tools.ref_manager import RefManager
        self.ref_manager = RefManager()
        
    async def navigate(self, url: str) -> str:
        """Navigates to URL. For searching, use google_search."""
        import os
        
        # FIX: Ensure HOME is set for Playwright (Windows Issue)
        if "HOME" not in os.environ:
             os.environ["HOME"] = os.environ.get("USERPROFILE", "")
             
        # Absolute path for persistent profile
        profile_path = os.path.abspath("chrome_profile")
        
        launch_opts = {
            "headless": False,
            "userDataDir": profile_path,
            "args": ["--start-maximized", "--window-size=1920,1080", "--no-default-browser-check", "--disable-infobars"]
        }
        
        # Sanitization: Ensure protocol exists
        if not url.startswith(("http://", "https://")):
             url = f"https://{url}"
             
        try:
            # Network Idle Strategy: Wait for initial load
            result = await self.mcp.call_tool("puppeteer_navigate", url=url, launchOptions=launch_opts)
            
            # Reset Refs on navigation
            self.ref_manager.reset()
            
            # Post-Navigation Smart Wait
            # Wait for meaningful state: URL changed or body loaded
            await self._wait_for_selector("body", timeout=10)
            
            title_url = await self.mcp.call_tool("puppeteer_evaluate", script="document.title + ' | ' + window.location.href")
            return f"Navigated to {url}. Page: {title_url}"
        except Exception as e:
            return f"Error navigating: {str(e)}"

    async def google_search(self, query: str) -> str:
        """Performs a Google Search for the query."""
        import urllib.parse
        encoded = urllib.parse.quote(query)
        url = f"https://www.google.com/search?q={encoded}"
        return await self.navigate(url)

    async def go_back(self) -> str:
        """Navigates back to the previous page."""
        try:
            await self.mcp.call_tool("puppeteer_evaluate", script="window.history.back()")
            await asyncio.sleep(1)
            title_url = await self.mcp.call_tool("puppeteer_evaluate", script="document.title + ' | ' + window.location.href")
            self.ref_manager.reset()
            return f"Navigated back. Page: {title_url}"
        except Exception as e:
            return f"Error going back: {str(e)}"

    async def close_popups(self) -> str:
        """Automatically dismisses common popups, cookie banners, and modals."""
        js_code = """
        (() => {
            const selectors = [
                // Cookie banners
                '[class*="cookie"] button', '[id*="cookie"] button',
                '[class*="consent"] button', '[id*="consent"] button',
                'button[class*="accept"]', 'button[class*="agree"]',
                // Close buttons
                '[aria-label="Close"]', '[aria-label="Закрыть"]',
                'button[class*="close"]', '.modal button.close',
                // Dismiss/decline
                'button[class*="dismiss"]', 'button[class*="decline"]',
                // Common Russian patterns
                'button:has-text("Принять")', 'button:has-text("Закрыть")',
                'button:has-text("ОК")', 'button:has-text("Понятно")'
            ];
            
            let closed = 0;
            for (const sel of selectors) {
                try {
                    const els = document.querySelectorAll(sel);
                    els.forEach(el => {
                        if (el.offsetWidth > 0 && el.offsetHeight > 0) {
                            el.click();
                            closed++;
                        }
                    });
                } catch(e) {}
            }
            
            // Also try pressing Escape
            document.dispatchEvent(new KeyboardEvent('keydown', {key: 'Escape', bubbles: true}));
            
            return closed > 0 ? 'Closed ' + closed + ' popup(s)' : 'No popups found';
        })();
        """
        try:
            result = await self.mcp.call_tool("puppeteer_evaluate", script=js_code)
            return result
        except Exception as e:
            return f"Error closing popups: {str(e)}"

    async def batch_click(self, element_ids: list) -> str:
        """Clicks multiple elements in sequence. Much faster than separate calls."""
        results = []
        for eid in element_ids:
            try:
                r = await self.click(element_id=str(eid))
                results.append(f"{eid}: {r}")
                await asyncio.sleep(0.2)
            except Exception as e:
                results.append(f"{eid}: Error - {e}")
        return "\n".join(results)


    async def scan_page(self, max_scrolls: int = 3) -> str:
        """
        Smart Page Scanning:
        1. Captures current text.
        2. Scrolls down.
        3. Repeats `max_scrolls` times.
        4. Returns combined, deduplicated content.
        Useful for long lists (emails, feeds).
        """
        combined_content = []
        seen_hashes = set()
        
        for i in range(max_scrolls):
            # 1. Get Text
            try:
                # We use perception for structure, but generic text for speed
                # Or we can just get the 'innerText' of the body
                text = await self.mcp.call_tool("puppeteer_evaluate", script="document.body.innerText")
                
                # Simple dedup based on line hashes
                lines = text.split('\n')
                new_lines = []
                for line in lines:
                    line_clean = line.strip()
                    if not line_clean: continue
                    h = hash(line_clean)
                    if h not in seen_hashes:
                        seen_hashes.add(h)
                        new_lines.append(line_clean)
                
                if new_lines:
                     combined_content.append(f"--- SCREEN {i+1} ---")
                     combined_content.extend(new_lines)
            except Exception as e:
                combined_content.append(f"Error scanning screen {i+1}: {e}")

            # 2. Scroll
            if i < max_scrolls - 1:
                await self.scroll("down", 2)
                await asyncio.sleep(1.0) # Wait for lazy load
        
        return "\n".join(combined_content)


    async def click_sequence(self, element_ids: List[str]) -> str:
        """
        Clicks multiple elements in sequence with small delays.
        Prevents losing state/selection between clicks on dynamic pages.
        
        Args:
            element_ids: List of element refs to click in order.
        """
        if not element_ids:
            return "Error: No element IDs provided"
        
        results = []
        clicked_count = 0
        
        for eid in element_ids:
            try:
                ref_info = self.ref_manager.get_selector_info(str(eid))
                if ref_info:
                    result = await self._click_ref(ref_info)
                    if "Clicked" in result or "Robust" in result:
                        clicked_count += 1
                        results.append(f"Clicked {eid}")
                    await asyncio.sleep(0.1)
            except Exception as e:
                results.append(f"Failed to click {eid}: {e}")
        
        return f"Completed sequence. Success: {clicked_count}/{len(element_ids)}. " + "; ".join(results[-3:])




    async def extract_content(self, instruction: str, schema: str = "") -> str:
        """Generic Data Extraction."""
        if not self.dom_agent:
             return "Error: DOM Sub-agent not initialized (No API Key)."
        
        # Scroll Logic if instruction implies list/scanning
        if "list" in instruction.lower() or "scan" in instruction.lower() or "all" in instruction.lower():
             await self.scroll("down", 2)
             await asyncio.sleep(1)
        
        html = await self._get_interactive_tree()
        data = self.dom_agent.extract_data(instruction, html)
        return f"Extracted Data:\n{data}"
        
    async def scroll(self, direction: str = "down", amount: int = 1) -> str:
        """
        Scrolls the page or the largest scrollable container.
        """
        try:
            scroll_by = 300 * amount
            if direction == "up":
                scroll_by = -scroll_by
            
            # IMPROVED: Smart Scrolling
            # 1. Try window scroll
            # 2. If no change, find the most 'scrollable' element in view
            js_scroll = f"""
            (() => {{
                const oldX = window.scrollX;
                const oldY = window.scrollY;
                
                // 1. Try Window Scroll
                window.scrollBy(0, {scroll_by});
                
                // Check if it moved
                if (Math.abs(window.scrollY - oldY) > 10) return "Window scrolled";
                
                // 2. Find Inner Scrollable
                // Find visible elements with overflowY and scrollable height
                // OPTIMIZED: Use specific tags instead of *
                const potentialScrollables = document.querySelectorAll('div, section, main, ul, ol, table, article, aside');
                const scrollables = Array.from(potentialScrollables).filter(el => {{
                    const style = window.getComputedStyle(el);
                    return (style.overflowY === 'auto' || style.overflowY === 'scroll') && 
                           el.scrollHeight > el.clientHeight &&
                           el.getBoundingClientRect().height > 100;
                }});
                
                if (scrollables.length > 0) {{
                    // Pick the one with largest scrollHeight
                    const target = scrollables.sort((a,b) => b.scrollHeight - a.scrollHeight)[0];
                    target.scrollBy(0, {scroll_by});
                    return "Inner container scrolled";
                }}
                
                return "Nothing left to scroll";
            }})();
            """
            result = await self.mcp.call_tool("puppeteer_evaluate", script=js_scroll)
            return result
        except Exception as e:
            return f"Error scrolling: {str(e)}"

    async def wait(self, mode: str, value: str) -> str:
        """Unified Wait."""
        try:
            if mode == "time":
                 sec = float(value)
                 await asyncio.sleep(sec)
                 return f"Waited {sec}s"
            elif mode == "condition":
                 return await self._wait_for_text(value)
            return "Unknown wait mode"
        except Exception as e:
            return f"Error in wait: {str(e)}"

    async def get_page_status(self, include_screenshot: bool = True) -> str:
        """Deprecated: Use get_perception for autonomous agent runs."""
        try:
            if include_screenshot:
                  await self.mcp.call_tool("puppeteer_screenshot", name="status", width=1920, height=1080)
            
            js_script = "document.title + ' | ' + window.location.href"
            info = await self.mcp.call_tool("puppeteer_evaluate", script=js_script)
            return f"Status: {info}"
        except Exception as e:
            return f"Error getting status: {str(e)}"

    async def get_perception(self) -> str:
        """
        Updates the Virtual Reference System (Virtual Tree).
        Returns an Accessibility Tree string with @eIDs.
        User does NOT see yellow labels anymore.
        """
        try:
            # 1. Inject Virtual Tree Script
            # Read script from file roughly to ensure it's fresh
            script_path = os.path.join("utils", "virtual_tree.js")
            if os.path.exists(script_path):
                with open(script_path, "r", encoding="utf-8") as f:
                    js_code = f.read()
            else:
                 return "Error: utils/virtual_tree.js not found."

            # 2. Get JSON Tree from Browser
            json_tree_str = await self.mcp.call_tool("puppeteer_evaluate", script=js_code)
            
            # DEBUG: Log what we got back
            print(f"[DEBUG] puppeteer_evaluate returned type: {type(json_tree_str)}")
            if json_tree_str:
                print(f"[DEBUG] First 200 chars: {str(json_tree_str)[:200]}")
            else:
                print(f"[DEBUG] Empty or None result!")

            # Handle cases where result is not a string
            if json_tree_str is None:
                return "Perception Error: Browser returned None. Page may not be loaded."
            if not isinstance(json_tree_str, str):
                json_tree_str = str(json_tree_str)
            
            # FIX: Extract JSON array from puppeteer result
            # Format is usually: 'Execution result:\n"[{...}]"' (with escaped quotes inside)
            import re
            
            # Debug: print what we're trying to parse
            print(f"[DEBUG] Attempting to parse, length={len(json_tree_str)}")
            
            # Method 1: Find JSON array directly with regex
            # The JSON is inside quotes and escaped, so we need to find it and unescape
            if json_tree_str.startswith('['):
                # Already clean JSON
                pass
            elif '"[' in json_tree_str:
                # Extract between first "[ and last ]"
                start = json_tree_str.find('"[')
                end = json_tree_str.rfind(']"')
                if start != -1 and end != -1:
                    json_tree_str = json_tree_str[start+1:end+1]  # Include [ and ]
                    # Unescape: \" -> " and \\ -> \
                    json_tree_str = json_tree_str.replace('\\"', '"').replace('\\\\', '\\')
                    print(f"[DEBUG] Extracted JSON, starts with: {json_tree_str[:50]}")
            elif 'Execution result:' in json_tree_str:
                # Fallback: split and clean
                parts = json_tree_str.split('Execution result:', 1)
                if len(parts) > 1:
                    json_tree_str = parts[1].strip().strip('"')
                    json_tree_str = json_tree_str.replace('\\"', '"')
            
            if not json_tree_str.startswith('['):
                print(f"[DEBUG] FAILED: starts with '{json_tree_str[:30]}'")
                return f"Perception Error: Could not extract JSON. Raw starts with: {json_tree_str[:50]}"
            
            # 3. Process into Accessibility Tree & Update Refs
            tree_view = self.ref_manager.process_virtual_tree(json_tree_str)
            
            # 4. Take Screenshot (clean, no labels)
            await self.mcp.call_tool("puppeteer_screenshot", name="perception", width=1920, height=1080)
            
            return f"Perception Updated. Accessibility Tree:\n{tree_view}"
        except Exception as e:
            import traceback
            traceback.print_exc()
            return f"Perception Error: {str(e)}"

    async def click(self, element_id: str = None, target: str = None) -> str:
        """Clicks an element by its Virtual Ref (@e1) or a generic target."""
        try:
            # 1. Try Virtual Ref (Priority)
            # The agent might pass 'e12' or '@e12' or 'ref=e12'
            if element_id:
                ref_info = self.ref_manager.get_selector_info(str(element_id))
                if ref_info:
                    return await self._click_ref(ref_info)
                # If we have an ID but it's not in the map, maybe it's old metadata or hallucination
                # We can try falling back to it being a selector?
                # But usually it's better to fail fast on stale refs.
                return f"Error: Reference '{element_id}' not found. Please updated perception."
            
            # 2. Try Target (Legacy/Fallback)
            if target:
                if self.ref_manager.get_ref(target):
                     # Loop back if they put the ref in 'target'
                     return await self.click(element_id=target)
                return await self._smart_click(target)
                
            return "Error: either element_id (e.g. '@e1') or target selector is required."
        except Exception as e:
            return f"Click Error: {str(e)}"

    async def type_text(self, element_id: str = None, target: str = None, text: str = "") -> str:
        """Types text into an element by its Virtual Ref (@e1) or a generic target."""
        try:
            # 1. Try Virtual Ref
            if element_id:
                 ref_info = self.ref_manager.get_selector_info(str(element_id))
                 if ref_info:
                      return await self._type_ref(ref_info, text)
                 return f"Error: Reference '{element_id}' not found."

            # 2. Try Target
            if target:
                if self.ref_manager.get_ref(target):
                     return await self.type_text(element_id=target, text=text)

                return await self._type_selector(target, text)
                
            return "Error: either element_id or target selector is required."
        except Exception as e:
            return f"Type Error: {str(e)}"

    async def perform_keyboard_action(self, key: str) -> str:
        """Press a key using JS keyboard event simulation."""
        try:
            # Map common key names
            key_map = {
                "Enter": "Enter",
                "Escape": "Escape",
                "Tab": "Tab",
                "Backspace": "Backspace",
                "Delete": "Delete",
                "ArrowDown": "ArrowDown",
                "ArrowUp": "ArrowUp",
                "d": "d",  # Gmail delete shortcut
                "#": "#",  # Gmail delete
            }
            js_key = key_map.get(key, key)
            
            js_code = f"""
            (() => {{
                const activeEl = document.activeElement || document.body;
                const event = new KeyboardEvent('keydown', {{
                    key: '{js_key}',
                    code: 'Key{js_key.upper() if len(js_key) == 1 else js_key}',
                    bubbles: true
                }});
                activeEl.dispatchEvent(event);
                return 'Pressed key: {js_key}';
            }})();
            """
            return await self.mcp.call_tool("puppeteer_evaluate", script=js_code)
        except Exception as e:
            return f"Error pressing key: {str(e)}"

    async def _click_ref(self, ref_info: dict) -> str:
        """Executes a robust click - tries native Puppeteer click first, then JS fallback."""
        
        # Priority 1: Use native Puppeteer click with selector (most reliable for complex apps)
        if ref_info.get('selector'):
            selector = ref_info['selector']
            try:
                result = await self.mcp.call_tool("puppeteer_click", selector=selector)
                if "Error" not in str(result):
                    return f"Native Clicked: {selector[:30]}"
            except Exception:
                pass  # Fallback to JS click
        
        # Priority 2: Coordinate-based click (for elements without good selectors)
        js_finder = self._build_ref_finder_js(ref_info)
        
        # Get element coordinates first
        js_coords = f"""
        (() => {{
            {js_finder}
            if (el) {{
                const rect = el.getBoundingClientRect();
                return JSON.stringify({{
                    x: Math.round(rect.x + rect.width / 2),
                    y: Math.round(rect.y + rect.height / 2),
                    found: true
                }});
            }}
            return JSON.stringify({{found: false}});
        }})();
        """
        
        try:
            coords_result = await self.mcp.call_tool("puppeteer_evaluate", script=js_coords)
            import json
            coords_str = coords_result.replace('Execution result:\n', '').strip().strip('"')
            coords = json.loads(coords_str)
            
            if coords.get('found'):
                # Try native click at coordinates
                try:
                    await self.mcp.call_tool("puppeteer_click", 
                        selector=f"document.elementFromPoint({coords['x']}, {coords['y']})")
                except Exception:
                    pass
        except Exception:
            pass
        
        # Priority 3: JS event simulation (fallback)
        js_click = f"""
        (() => {{
            {js_finder}
            if (el) {{
                const name = (el.innerText || el.getAttribute('aria-label') || 'Element').substring(0, 20);
                
                // Scroll into view first
                el.scrollIntoViewIfNeeded ? el.scrollIntoViewIfNeeded() : el.scrollIntoView({{block: 'center'}});
                
                // Sequence of events to trigger framework listeners
                el.dispatchEvent(new MouseEvent('mouseover', {{ bubbles: true, cancelable: true }}));
                el.dispatchEvent(new MouseEvent('mousedown', {{ bubbles: true, cancelable: true, button: 0 }}));
                el.focus();
                el.dispatchEvent(new MouseEvent('mouseup', {{ bubbles: true, cancelable: true, button: 0 }}));
                el.click();
                
                return 'JS Clicked: ' + name;
            }}
            return 'Error: Element not found in DOM during action execution.';
        }})();
        """
        return await self.mcp.call_tool("puppeteer_evaluate", script=js_click)

    async def _type_ref(self, ref_info: dict, text: str) -> str:
        js_finder = self._build_ref_finder_js(ref_info)
        # Escape text for JS
        escaped_text = text.replace('\\', '\\\\').replace("'", "\\'")
        js_type = f"""
        (() => {{
            {js_finder}
            if (el) {{
                el.focus();
                el.value = '';
                el.value = '{escaped_text}';
                el.dispatchEvent(new Event('input', {{ bubbles: true }}));
                el.dispatchEvent(new Event('change', {{ bubbles: true }}));
                return 'Typed "' + '{escaped_text}' + '"';
            }}
            return 'Error: Input element not found.';
        }})();
        """
        return await self.mcp.call_tool("puppeteer_evaluate", script=js_type)

    def _build_ref_finder_js(self, ref_info: dict) -> str:
        """Generates JS snippet to find 'el' based on Ref Info."""
        # Priority 1: Use cached selector if available
        if ref_info.get('selector'):
            selector = ref_info['selector'].replace("'", "\\'").replace("\\", "\\\\")
            return f"const el = document.querySelector('{selector}');"
        
        # Priority 2: Use Role/Name Matcher
        role = ref_info.get('role', 'generic')
        raw_name = ref_info.get('name', '')
        index = ref_info.get('index', 0)
        
        # Properly escape name for JS string
        # Handle newlines, quotes, backslashes
        name = raw_name.replace("\\", "\\\\")  # Escape backslashes first
        name = name.replace("\n", " ")  # Replace newlines with space
        name = name.replace("\r", "")   # Remove carriage returns
        name = name.replace("'", "\\'")  # Escape single quotes  
        name = name.replace('"', '\\"')  # Escape double quotes
        name = name[:50]  # Truncate long names for matching
        
        # More robust element finder
        # OPTIMIZED: Use specific tags instead of * to avoid freezing on large pages
        return f"""
        const candidates = document.querySelectorAll('a, button, input, select, textarea, [role], [tabindex], [onclick], span, div');
        const els = Array.from(candidates).filter(el => {{
            const tag = el.tagName.toLowerCase();
            const elRole = el.getAttribute('role') || 
                          (tag === 'button' ? 'button' : 
                           tag === 'a' ? 'link' : 
                           tag === 'input' ? 'textbox' : 'generic');
            const elName = (el.innerText || el.getAttribute('aria-label') || el.getAttribute('title') || '').trim();
            
            // Role match
            const targetRole = '{role}';
            const roleMatch = elRole === targetRole || 
                            (targetRole === 'button' && (tag === 'button' || el.getAttribute('role') === 'button')) ||
                            (targetRole === 'link' && tag === 'a') ||
                            (targetRole === 'checkbox' && el.getAttribute('role') === 'checkbox');
            
            // Name match (substring for long names)
            const targetName = '{name}'.substring(0, 30);
            const nameMatch = elName.includes(targetName) || targetName.includes(elName.substring(0, 30));
            
            return roleMatch && (nameMatch || !targetName);
        }});
        const el = els[{index}] || els[0];
        """

    # --- Internal Helpers ---

    async def _smart_click(self, item: str) -> str:
        """Determines best click strategy: Selector -> Text -> DOM Search."""
        
        # 1. Selector Filter (The "React-ID" Trap)
        is_bad_id = False
        if item.startswith("#") or item.startswith("id="):
             id_part = item.replace("#", "").replace("id=", "").replace('"', "")
             # Check for common dynamic patterns: :r1:, x8f2 (random hex), ember123
             if ":" in id_part or (len(id_part) > 8 and any(c.isdigit() for c in id_part)):
                  is_bad_id = True
                  # Steering hint but continue to try other methods, don't just crash
        
        # 2. Try as Selector (if it looks stable)
        if not is_bad_id and (item.startswith("#") or item.startswith(".") or "[" in item):
             try:
                 return await self._click_selector(item)
             except:
                 pass # Fallthrough

        # 3. Try as Text (JS Scan) - Often more robust for "Add to Cart" than random IDs
        res = await self._find_and_click_text(item)
        if "Clicked" in res:
             return res
             
        # 4. Fallback: DOM Specialist (Vision/Structure)
        if self.dom_agent:
             # Try refreshing tree
             html = await self._get_interactive_tree()
             sel = self.dom_agent.query_dom(item, html)
             
             # Validation: Don't let Sub-agent return a bad ID either
             if sel and (":" in sel or "NOT_FOUND" in sel):
                  return "DOM Agent could not find a stable selector. Try using a text label."
                  
             if sel and not "not found" in sel.lower() and not "error" in sel.lower():
                  try:
                      return await self._click_selector(sel)
                  except:
                      return f"DOM Agent found '{sel}' but click failed."
        
        return "Not Found. Try scrolling?"

    async def _click_selector(self, selector: str) -> str:
        """
        Robust Click with:
        1. Visibility Check
        2. Obscured Check (is covered by modal?)
        3. Scroll-to-view
        4. JS Force Click Fallback
        """
        try:
            # 1. Wait for existence
            found = await self._wait_for_selector(selector, timeout=5)
            if not found:
                 raise Exception(f"Selector {selector} not found.")

            # 2. Check for Obstruction / Intercepted Clicks
            # We try standard click first. If it fails due to "element is obscured", we catch it.
            try:
                await self.mcp.call_tool("puppeteer_click", selector=selector)
                # Success checks
                await asyncio.sleep(0.3)
                current_url = await self.mcp.call_tool("puppeteer_evaluate", script="window.location.href")
                return f"Clicked {selector}. (URL: {current_url})"
            except Exception as e:
                err_msg = str(e).lower()
                if "obscured" in err_msg or "intercepts" in err_msg:
                    # 3. Handle Obstruction: JS Click (Force)
                    # Often cookie banners or stick headers block the view. 
                    # A JS click bypasses the "point at x,y" check.
                    js_force = f"document.querySelector('{selector}').click()"
                    await self.mcp.call_tool("puppeteer_evaluate", script=js_force)
                    return f"Clicked {selector} (Force JS - Element was obscured)."
                
                raise e # Re-raise real errors

        except Exception as final_e:
             return f"Failed to click {selector}. Error: {self._format_error(final_e)}"

    def _format_error(self, e: Exception) -> str:
        """Converts raw stack traces into AI Advice."""
        msg = str(e)
        if "not found" in msg:
             return "Element missing. Try 'get_perception' to refresh IDs."
        if "detached" in msg:
             return "Element removed from DOM. Page updated? Refresh perception."
        return msg[:200]


    async def _type_selector(self, selector: str, text: str) -> str:
         """Types text into a selector using pure JS (no MCP key_press)."""
         # Wait for element
         found = await self._wait_for_selector(selector, timeout=5)
         if not found:
             return f"Error: Input {selector} not found."

         # Escape text for JS
         escaped_text = text.replace('\\', '\\\\').replace("'", "\\'")
         
         # Use pure JS to focus, clear, and set value
         js_type = f"""
         (() => {{
             const el = document.querySelector('{selector}');
             if (el) {{
                 el.focus();
                 el.value = '';
                 el.value = '{escaped_text}';
                 el.dispatchEvent(new Event('input', {{ bubbles: true }}));
                 el.dispatchEvent(new Event('change', {{ bubbles: true }}));
                 return 'Typed into ' + '{selector}';
             }}
             return 'Element not found';
         }})();
         """
         return await self.mcp.call_tool("puppeteer_evaluate", script=js_type)

    async def _find_and_click_text(self, text: str) -> str:
        # Robust JS Finder
        js = f"""
        (() => {{
            const search = "{text.lower().replace('"', '\\"')}";
            const els = Array.from(document.querySelectorAll('a, button, div[role="button"], input[type="submit"], span, div'));
            
            function isVisible(e) {{
                return !!(e.offsetWidth || e.offsetHeight || e.getClientRects().length);
            }}

            // Priority 1: Exact match (trimmed) & Visible
            let target = els.find(e => isVisible(e) && e.innerText && e.innerText.trim().toLowerCase() === search);
            
            // Priority 2: Partial match in text high up in hierarchy (button/a)
            if (!target) {{
                target = els.find(e => isVisible(e) && ['A','BUTTON'].includes(e.tagName) && e.innerText && e.innerText.toLowerCase().includes(search));
            }}
            
            // Priority 3: Aria/Title
            if (!target) {{
                target = els.find(e => isVisible(e) && (
                    (e.getAttribute('aria-label') && e.getAttribute('aria-label').toLowerCase().includes(search)) || 
                    (e.getAttribute('title') && e.getAttribute('title').toLowerCase().includes(search))
                ));
            }}
            
            if (target) {{
                target.click();
                return 'Clicked ' + (target.innerText.substring(0,30) || 'Element');
            }}
            return 'Not Found';
        }})();
        """
        try:
             return await self.mcp.call_tool("puppeteer_evaluate", script=js)
        except:
             return "JS Click Error"

    async def _wait_for_selector(self, selector: str, timeout: int = 10) -> bool:
        """Manual poll for selector existence."""
        start = 0
        while start < timeout:
             js = f"!!document.querySelector('{selector}')"
             exists = await self.mcp.call_tool("puppeteer_evaluate", script=js)
             if str(exists).lower() == "true": 
                  return True
             await asyncio.sleep(0.5)
             start += 0.5
        return False

    async def _wait_for_text(self, text: str) -> str:
        # Simple poll
        for _ in range(30):
             content = await self.mcp.call_tool("puppeteer_evaluate", script="document.body.innerText")
             if text in content:
                  return f"Found text: {text}"
             await asyncio.sleep(1.0)
        return f"Current page text does not contain: {text}"

    async def _get_interactive_tree(self) -> str:
        """
        Returns a cleaned, structural HTML representation of the page.
        Supports IFrames and Shadow DOM recursion.
        """
        js = """
        (() => {
            function clean(node) {
                if (node.nodeType === 3) { // Text node
                    return node.textContent.trim().replace(/\\s+/g, ' ');
                }
                if (node.nodeType !== 1) return ''; 
                
                const tag = node.tagName.toLowerCase();
                // FIXED: Removed 'iframe' from skipTags to allow Gmail parsing
                const skipTags = ['script', 'style', 'svg', 'path', 'noscript', 'meta', 'link'];
                if (skipTags.includes(tag)) return '';
                
                const importantAttrs = ['id', 'class', 'role', 'href', 'title', 'alt', 'type', 'data-testid', 'name', 'placeholder', 'aria-label'];
                
                let attrs = '';
                for (let name of importantAttrs) {
                    if (node.hasAttribute(name)) {
                        let val = node.getAttribute(name);
                        if (val.length > 50) val = val.substring(0, 47) + "...";
                        attrs += ` ${name}="${val.replace(/"/g, "'")}"`;
                    }
                }
                
                let content = '';
                
                // 1. Regular Children
                if (node.childNodes && node.childNodes.length > 0) {
                     node.childNodes.forEach(child => {
                         let c = clean(child);
                         if (c) content += c + ' ';
                     });
                }
                
                // 2. Shadow DOM Support (Piercing)
                if (node.shadowRoot) {
                     node.shadowRoot.childNodes.forEach(child => {
                         let c = clean(child);
                         if (c) content += " [Shadow] " + c + ' ';
                     });
                }
                
                // 3. IFrame Support (Recursive)
                if (tag === 'iframe') {
                     try {
                         if (node.contentDocument && node.contentDocument.body) {
                             content += " [IFrame] " + clean(node.contentDocument.body) + " ";
                         }
                     } catch (e) {
                         // Cross-origin iframes might block access
                         content += " [IFrame Blocked] ";
                     }
                }

                content = content.trim();
                
                const isStructural = ['div', 'span', 'section', 'header', 'footer'].includes(tag);
                const hasAttributes = attrs.length > 0;
                
                if (isStructural && !hasAttributes && !content) return '';
                if (!content && !hasAttributes && !['input', 'img', 'br', 'hr', 'iframe'].includes(tag)) return '';
                
                return `<${tag}${attrs}>${content}</${tag}>`;
            }
            return clean(document.body);
        })();
        """
        try:
             return await self.mcp.call_tool("puppeteer_evaluate", script=js)
        except Exception as e:
             return f"Error getting tree: {str(e)}"
