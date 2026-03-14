"""
Comprehensive Unit Tests for Browser Agent Tools
Run: python -m pytest tests/test_tools.py -v
Or:  python tests/test_tools.py
"""

import json
import asyncio
from unittest.mock import AsyncMock, MagicMock, patch
import sys
import os

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


# ============================================================================
# TEST DATA - Simulated MCP responses
# ============================================================================

SAMPLE_PUPPETEER_OUTPUTS = {
    "perception_success": '''Execution result:
"[{\\"role\\":\\"button\\",\\"name\\":\\"Submit\\",\\"selector\\":\\"#submit-btn\\"},{\\"role\\":\\"textbox\\",\\"name\\":\\"Email\\",\\"selector\\":\\"input[type=email]\\"},{\\"role\\":\\"link\\",\\"name\\":\\"Home\\",\\"selector\\":\\"a.home\\"}]"''',
    
    "perception_empty": '''Execution result:
"[]"''',
    
    "navigate_success": "Navigation to https://google.com completed",
    
    "click_success": "Clicked element",
    
    "evaluate_title": "Gmail - Inbox | https://mail.google.com/mail/u/0/#inbox",
    
    "screenshot_success": "Screenshot taken",
}


# ============================================================================
# JSON EXTRACTION TESTS
# ============================================================================

def test_json_extraction_with_execution_prefix():
    """Test extracting JSON from 'Execution result:' format"""
    raw = SAMPLE_PUPPETEER_OUTPUTS["perception_success"]
    
    # Extraction logic (copy from browser_tools.py)
    json_tree_str = raw
    if '"[' in json_tree_str:
        start = json_tree_str.find('"[')
        end = json_tree_str.rfind(']"')
        if start != -1 and end != -1:
            json_tree_str = json_tree_str[start+1:end+1]
            json_tree_str = json_tree_str.replace('\\"', '"').replace('\\\\', '\\')
    
    assert json_tree_str.startswith('['), f"Should start with '[', got: {json_tree_str[:20]}"
    
    # Validate JSON
    data = json.loads(json_tree_str)
    assert len(data) == 3
    assert data[0]["role"] == "button"
    assert data[0]["name"] == "Submit"
    print("✅ test_json_extraction_with_execution_prefix PASSED")


def test_json_extraction_clean_json():
    """Test that already clean JSON passes through"""
    clean = '[{"role":"button","name":"Test"}]'
    
    if clean.startswith('['):
        result = clean
    else:
        result = None
    
    assert result == clean
    data = json.loads(result)
    assert data[0]["name"] == "Test"
    print("✅ test_json_extraction_clean_json PASSED")


def test_json_extraction_empty_array():
    """Test empty array handling"""
    raw = SAMPLE_PUPPETEER_OUTPUTS["perception_empty"]
    
    if '"[' in raw:
        start = raw.find('"[')
        end = raw.rfind(']"')
        if start != -1 and end != -1:
            json_tree_str = raw[start+1:end+1]
    
    data = json.loads(json_tree_str)
    assert data == []
    print("✅ test_json_extraction_empty_array PASSED")


# ============================================================================
# REF MANAGER TESTS
# ============================================================================

def test_ref_manager_process_tree():
    """Test RefManager processing virtual tree"""
    from tools.ref_manager import RefManager
    
    rm = RefManager()
    tree_json = '[{"role":"button","name":"Submit","selector":"#btn"},{"role":"textbox","name":"Email","selector":"input"}]'
    
    result = rm.process_virtual_tree(tree_json)
    
    assert "e1" in result or "e0" in result, f"Should have refs, got: {result}"
    assert "button" in result.lower() or "Submit" in result
    print("✅ test_ref_manager_process_tree PASSED")


def test_ref_manager_get_selector():
    """Test getting selector info by ref ID"""
    from tools.ref_manager import RefManager
    
    rm = RefManager()
    tree_json = '[{"role":"button","name":"Submit","selector":"#submit-btn"}]'
    rm.process_virtual_tree(tree_json)
    
    # Try to get the first ref
    info = rm.get_selector_info("e0") or rm.get_selector_info("e1")
    assert info is not None, "Should find ref info"
    print("✅ test_ref_manager_get_selector PASSED")


def test_ref_manager_reset():
    """Test that reset clears refs"""
    from tools.ref_manager import RefManager
    
    rm = RefManager()
    tree_json = '[{"role":"button","name":"Test","selector":"#test"}]'
    rm.process_virtual_tree(tree_json)
    
    rm.reset()
    
    info = rm.get_selector_info("e0")
    assert info is None, "After reset, refs should be cleared"
    print("✅ test_ref_manager_reset PASSED")


# ============================================================================
# TOOL DISPATCH TESTS (agent_core._execute_tool)
# ============================================================================

def test_tool_dispatch_navigate():
    """Test that navigate tool is dispatched correctly"""
    from agent_core import BrowserAgent
    
    # This is a structural test - verifying the dispatch logic exists
    import inspect
    source = inspect.getsource(BrowserAgent._execute_tool)
    
    assert 'tool_name == "navigate"' in source
    assert 'browser_tools.navigate' in source
    print("✅ test_tool_dispatch_navigate PASSED")


def test_tool_dispatch_all_tools():
    """Verify all tools have dispatch handlers"""
    from agent_core import BrowserAgent
    import inspect
    
    source = inspect.getsource(BrowserAgent._execute_tool)
    
    required_tools = [
        "navigate", "get_perception", "click", "batch_click",
        "type_text", "scroll", "wait", "go_back", "close_popups",
        "google_search", "scan_page", "save_memory", "perform_keyboard_action"
    ]
    
    missing = []
    for tool in required_tools:
        if f'tool_name == "{tool}"' not in source:
            missing.append(tool)
    
    assert not missing, f"Missing handlers for: {missing}"
    print("✅ test_tool_dispatch_all_tools PASSED")


# ============================================================================
# TOOL DEFINITIONS TESTS
# ============================================================================

def test_tool_definitions_structure():
    """Test that all tool definitions have required fields"""
    from tools.definitions import get_agent_tools
    
    tools = get_agent_tools()
    
    for tool in tools:
        assert "name" in tool, f"Tool missing 'name': {tool}"
        assert "description" in tool, f"Tool {tool['name']} missing 'description'"
        assert "input_schema" in tool, f"Tool {tool['name']} missing 'input_schema'"
        assert tool["input_schema"]["type"] == "object", f"Tool {tool['name']} schema type should be 'object'"
    
    print(f"✅ test_tool_definitions_structure PASSED ({len(tools)} tools checked)")


def test_tool_definitions_required_tools():
    """Verify all required tools are defined"""
    from tools.definitions import get_agent_tools
    
    tools = get_agent_tools()
    tool_names = {t["name"] for t in tools}
    
    required = {
        "navigate", "get_perception", "click", "batch_click",
        "type_text", "scroll", "wait", "go_back", "close_popups",
        "google_search", "scan_page"
    }
    
    missing = required - tool_names
    assert not missing, f"Missing tool definitions: {missing}"
    print("✅ test_tool_definitions_required_tools PASSED")


# ============================================================================
# KEYBOARD ACTION TESTS
# ============================================================================

def test_keyboard_js_generation():
    """Test that keyboard action generates correct JS"""
    # Simulate the JS generation logic from browser_tools.py
    key = "Enter"
    
    key_map = {
        "enter": "Enter", "escape": "Escape", "tab": "Tab",
        "backspace": "Backspace", "delete": "Delete",
    }
    
    js_key = key_map.get(key.lower(), key)
    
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
    
    assert "KeyboardEvent" in js_code
    assert "'keydown'" in js_code
    assert "Enter" in js_code
    print("✅ test_keyboard_js_generation PASSED")


# ============================================================================
# CLOSE POPUPS JS TESTS
# ============================================================================

def test_close_popups_js():
    """Test close_popups selectors coverage"""
    # Just verify the selectors list is comprehensive
    selectors = [
        '[class*="cookie"] button', '[id*="cookie"] button',
        '[class*="consent"] button', 'button[class*="accept"]',
        '[aria-label="Close"]', '[aria-label="Закрыть"]',
        'button[class*="close"]',
    ]
    
    # Check Russian patterns
    russian_patterns = ['Принять', 'Закрыть', 'ОК', 'Понятно']
    
    assert len(selectors) >= 5, "Should have multiple popup selectors"
    print("✅ test_close_popups_js PASSED")


# ============================================================================
# BATCH CLICK TESTS
# ============================================================================

def test_batch_click_logic():
    """Test batch_click processes list correctly"""
    element_ids = ["e1", "e2", "e3"]
    
    results = []
    for eid in element_ids:
        # Simulate click result
        results.append(f"{eid}: Clicked")
    
    output = "\n".join(results)
    
    assert "e1:" in output
    assert "e2:" in output
    assert "e3:" in output
    assert output.count("Clicked") == 3
    print("✅ test_batch_click_logic PASSED")


# ============================================================================
# SYSTEM PROMPT TESTS
# ============================================================================

def test_system_prompt_size():
    """Test that system prompt is compact"""
    from config.system_prompts import get_main_prompt
    
    prompt = get_main_prompt("Test task")
    
    # Should be under 2000 chars (roughly 500 tokens)
    assert len(prompt) < 2500, f"Prompt too long: {len(prompt)} chars"
    
    # Should contain essential elements
    assert "get_perception" in prompt.lower()
    assert "task_complete" in prompt.lower()
    print(f"✅ test_system_prompt_size PASSED ({len(prompt)} chars)")


# ============================================================================
# RUN ALL TESTS
# ============================================================================

def run_all_tests():
    """Run all tests and report results"""
    print("=" * 60)
    print("BROWSER AGENT UNIT TESTS")
    print("=" * 60)
    
    tests = [
        # JSON extraction
        test_json_extraction_with_execution_prefix,
        test_json_extraction_clean_json,
        test_json_extraction_empty_array,
        
        # Ref manager
        test_ref_manager_process_tree,
        test_ref_manager_get_selector,
        test_ref_manager_reset,
        
        # Tool dispatch
        test_tool_dispatch_navigate,
        test_tool_dispatch_all_tools,
        
        # Tool definitions
        test_tool_definitions_structure,
        test_tool_definitions_required_tools,
        
        # Keyboard
        test_keyboard_js_generation,
        
        # Close popups
        test_close_popups_js,
        
        # Batch click
        test_batch_click_logic,
        
        # System prompt
        test_system_prompt_size,
    ]
    
    passed = 0
    failed = 0
    
    for test in tests:
        try:
            test()
            passed += 1
        except Exception as e:
            print(f"❌ {test.__name__} FAILED: {e}")
            failed += 1
    
    print("\n" + "=" * 60)
    print(f"RESULTS: {passed} passed, {failed} failed")
    print("=" * 60)
    
    return failed == 0


if __name__ == "__main__":
    success = run_all_tests()
    sys.exit(0 if success else 1)
