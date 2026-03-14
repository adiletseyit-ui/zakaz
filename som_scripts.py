from anthropic import Anthropic
from config.system_prompts import DOM_SUBAGENT_SYSTEM_PROMPT

class DOMSubAgent:
    """
    Specialized sub-agent for finding CSS selectors in HTML.
    Uses Claude Haiku for speed and cost efficiency.
    """
    
    def __init__(self, api_key: str):
        self.client = Anthropic(api_key=api_key)
        # FIXED: Use stable Sonnet model instead of invalid/future Haiku versions to avoid 404s
        self.model = "claude-3-haiku-20240307"
    
    def query_dom(self, description: str, html_snippet: str) -> str:
        """
        Find a CSS selector for an element described in natural language.
        
        Args:
            description: Natural language description (e.g., "The 'Add to Cart' button")
            html_snippet: HTML code snippet to search in (truncated to avoid overload)
            
        Returns:
            CSS selector or error message
        """
        
        # Truncate HTML to first 20000 chars (increased from roadmap's 2000 for better context, Haiku context is large)
        # But keeping it reasonable. 2000 is very small for modern pages. 
        # TZ says "Search over Dump" but main agent shouldn't see it. Sub-agent can see more.
        # Truncate HTML to save tokens, but give enough for context
        # Increased to 100k as per Senior Architect recommendation for large SPA pages
        limit = 100000
        html_truncated = html_snippet[:limit] if len(html_snippet) > limit else html_snippet
        
        try:
            message = self.client.messages.create(
                model=self.model,
                max_tokens=100,  # Sub-agent only needs to return a selector
                system=DOM_SUBAGENT_SYSTEM_PROMPT,
                messages=[
                    {
                        "role": "user",
                        "content": f"""
HTML:
{html_truncated}

Find the element: {description}
"""
                    }
                ]
            )
            return message.content[0].text.strip()
        except Exception as e:
            return f"Error in DOM Sub-agent: {str(e)}"

    def extract_data(self, instruction: str, html_snippet: str) -> str:
        """
        Extract structured data from HTML based on instruction.
        MANDATORY: Return CSS selectors for interactivity.
        """
        limit = 100000
        html_truncated = html_snippet[:limit] if len(html_snippet) > limit else html_snippet
        
        # Use the stable model
        models_to_try = [self.model]
        
        system_prompt = """You are a Data Extraction & DOM Mapping Agent.
        
CRITICAL RULE: "MAP, DON'T JUST SCRAPE"
For every item you extract (products, jobs, emails, links), you MUST include a 'selector' field.
The 'selector' must be a valid CSS selector that points to the specific interactive element (button, link, or card).

Example Output:
[
  {
    "name": "Burger",
    "price": "300",
    "selector": "div[data-id='1'] button.add"  <-- REQUIRED
  }
]
"""

        for model in models_to_try:
            try:
                message = self.client.messages.create(
                    model=model,
                    max_tokens=2000, # Increased for larger JSON
                    system=system_prompt,
                    messages=[
                        {
                            "role": "user",
                            "content": f"HTML:\n{html_truncated}\n\nTask: {instruction}\nReturn ONLY JSON."
                        }
                    ]
                )
                text = message.content[0].text.strip()
                # Strip markdown fences if present
                if text.startswith("```"):
                    text = text.split("\n", 1)[1]
                    if text.endswith("```"):
                        text = text.rsplit("\n", 1)[0]
                return text.strip()
            except Exception as e:
                last_error = e
                continue
        
        return f"Error extracting data: {str(last_error)}"

def create_query_dom_tool(dom_agent: DOMSubAgent, current_page_html: str):
    """
    Factory function: Creates a `query_dom` tool for the main agent.
    This is what the main agent calls when it says: "Find element X"
    Note: current_page_html needs to be fresh. This factory might be tricky if html changes.
    Better: query_dom implementation in main loop fetches html fresh.
    """
    # This function is in the roadmap but main.py usage logic is "Delegate to sub-agent" directly.
    # So I might not strictly need this factory if I handle it in the loop.
    # But I will include it for completeness of the module.
    def query_dom_impl(description: str) -> str:
        selector = dom_agent.query_dom(description, current_page_html)
        return selector
    
    return query_dom_impl
