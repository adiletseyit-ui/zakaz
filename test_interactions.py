import asyncio
import os
import json
from dotenv import load_dotenv
from tools.browser_tools import BrowserToolsWrapper
from utils.mcp_client import mcp_session

load_dotenv()

async def main():
    async with mcp_session() as mcp_client:
        tools = BrowserToolsWrapper(mcp_client)
        
        print("🚀 Navigating to Yandex Lavka...")
        await tools.navigate("https://lavka.yandex.ru/")
        await asyncio.sleep(5)
        
        # Strategy: Search instead of Recents (since Recents was empty/failed)
        search_items = [
            {"term": "Чизбургер", "name": "Cheeseburger"},
            {"term": "Картофель фри", "name": "Fries"}
        ]
        
        for item in search_items:
            print(f"🔍 Searching for {item['name']} ({item['term']})...")
            
            # Type in search box
            # We know the ID from previous debug tree: search-input-id
            await tools.type_text(target="#search-input-id", text=item['term'])
            await tools.perform_keyboard_action("Enter")
            
            await asyncio.sleep(5) # Wait for search results
            
            print(f"🛒 Adding {item['name']} to cart...")
            # We need to find the first "Add" button/price button for the results.
            # Using extract_content to find the best button.
            
            try:
                # Debug: check tree avail
                # tree = await tools._get_interactive_tree()
                # print(f"Tree len: {len(tree)}")
                
                # We ask for the FIRST product's add button.
                extraction = await tools.extract_content(
                    f"Find the 'Add' button (price button or plus icon) for the FIRST product in the search results for '{item['term']}'. Return selector.",
                    schema="{selector: str}"
                )
                print(f"Extraction: {extraction}")
                
                 # Clean JSON
                json_str = extraction
                if "Extracted Data:" in json_str: json_str = json_str.split("Extracted Data:")[1].strip()
                if "```" in json_str: json_str = json_str.split("```json")[-1].split("```")[0] if "```json" in json_str else json_str.split("```")[1].split("```")[0]
                
                data = json.loads(json_str.strip())
                if "selector" in data:
                    res = await tools.click(target=data["selector"])
                    print(f"Click Result: {res}")
                else:
                    print(f"❌ Could not find selector for {item['name']}")
                    
            except Exception as e:
                print(f"Error adding {item['name']}: {e}")
                
            # Clear search or navigate home to reset? 
            # Search bar usually persists, so we can just type over it? 
            # Better to click the "Home" logo or similar to reset context, or just type new search.
            # Let's try typing new search directly (it should clear/replace).
            # Actually, to be safe, let's navigate home between searches.
            await tools.navigate("https://lavka.yandex.ru/")
            await asyncio.sleep(3)

        print("📦 Going to Checkout...")
        # Usually a cart button at bottom or top right
        await tools.click(target="a[href='/cart']") # Try generic cart link or ask agent
        
        # Fallback: Ask agent to find cart button
        try:
             extract_cart = await tools.extract_content("Find the 'Cart' or 'Checkout' button selector.", schema="{selector: str}")
             # ... parse and click ... 
             # For now, let's just wait and check status
        except:
             pass

        status = await tools.get_page_status(include_screenshot=False)
        print(f"Final Status: {status}")

if __name__ == "__main__":
    asyncio.run(main())
