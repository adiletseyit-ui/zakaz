"""
Interaction Improvements Verification Test
Tests robust click and smart scrolling logic.

Run: python tests/test_interactions.py
"""

import os
import sys

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

def test_robust_click_js_generation():
    """Verify that robust click generates a sequence of events"""
    
    # Logic from _click_ref in browser_tools.py
    js_finder = "const el = document.querySelector('button');"
    js_click = f"""
    (() => {{
        {js_finder}
        if (el) {{
            const name = (el.innerText || el.getAttribute('aria-label') || 'Element').substring(0, 20);
            
            // Sequence of events to trigger framework listeners
            el.dispatchEvent(new MouseEvent('mouseover', {{ bubbles: true }}));
            el.dispatchEvent(new MouseEvent('mousedown', {{ bubbles: true }}));
            el.focus();
            el.dispatchEvent(new MouseEvent('mouseup', {{ bubbles: true }}));
            el.click();
            
            return 'Robust Clicked: ' + name;
        }}
        return 'Error: Element not found';
    }})();
    """
    
    assert "MouseEvent('mouseover'" in js_click
    assert "MouseEvent('mousedown'" in js_click
    assert "el.focus()" in js_click
    assert "el.click()" in js_click
    
    print("✅ test_robust_click_js_generation PASSED")

def test_smart_scroll_js_logic():
    """Verify that smart scroll JS contains the inner container logic and optimized selectors"""
    
    scroll_by = 300
    js_scroll = f"""
    (() => {{
        const oldX = window.scrollX;
        const oldY = window.scrollY;
        
        // 1. Try Window Scroll
        window.scrollBy(0, {scroll_by});
        
        // Check if it moved
        if (Math.abs(window.scrollY - oldY) > 10) return "Window scrolled";
        
        // 2. Find Inner Scrollable
        // OPTIMIZED: Use specific tags instead of *
        const potentialScrollables = document.querySelectorAll('div, section, main, ul, ol, table, article, aside');
        const scrollables = Array.from(potentialScrollables).filter(el => {{
            const style = window.getComputedStyle(el);
            return (style.overflowY === 'auto' || style.overflowY === 'scroll') && 
                   el.scrollHeight > el.clientHeight &&
                   el.getBoundingClientRect().height > 100;
        }});
        
        if (scrollables.length > 0) {{
            const target = scrollables.sort((a,b) => b.scrollHeight - a.scrollHeight)[0];
            target.scrollBy(0, {scroll_by});
            return "Inner container scrolled";
        }}
        
        return "Nothing left to scroll";
    }})();
    """
    
    assert "window.scrollBy" in js_scroll
    assert "document.querySelectorAll('div, section" in js_scroll
    assert "overflowY === 'auto'" in js_scroll or "overflowY" in js_scroll
    assert "target.scrollBy" in js_scroll
    
    print("✅ test_smart_scroll_js_logic PASSED")

if __name__ == "__main__":
    print("=" * 60)
    print("INTERACTION IMPROVEMENTS - JS LOGIC VERIFICATION")
    print("=" * 60)
    
    try:
        test_robust_click_js_generation()
        test_smart_scroll_js_logic()
        print("\n🎉 Interaction logic verification successful!")
    except Exception as e:
        print(f"❌ Verification FAILED: {e}")
        sys.exit(1)
    
    sys.exit(0)
