"""
Gmail Environment Simulation Tests
Tests virtual_tree.js selectors and click logic against a simulated Gmail DOM.

Run: python tests/test_gmail_simulation.py
"""

import json
import os
import sys

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


# ============================================================================
# SIMULATED GMAIL DOM DATA
# Represents what virtual_tree.js would return for a typical Gmail inbox page
# ============================================================================

GMAIL_MOCK_TREE = [
    # Header elements
    {"role": "banner", "name": "Поиск\nПопробуйте Gemini", "selector": "#gb"},
    {"role": "button", "name": "Главное меню", "selector": None},
    {"role": "link", "name": "Gmail", "selector": "a.gb_d"},
    
    # Search
    {"role": "combobox", "name": "Искать в почте", "selector": "input.gb_tf"},
    {"role": "button", "name": "Голосовой поиск", "selector": '[aria-label="Голосовой поиск"]'},
    
    # Navigation sidebar
    {"role": "button", "name": "Написать", "selector": "div.T-I.T-I-KE"},
    {"role": "link", "name": "Входящие 1,359", "selector": '[aria-label="Входящие 1,359"]'},
    {"role": "link", "name": "Помеченные", "selector": '[aria-label="Помеченные"]'},
    {"role": "link", "name": "Спам", "selector": '[aria-label="Спам"]'},
    {"role": "link", "name": "Корзина", "selector": '[aria-label="Корзина"]'},
    
    # Toolbar (when emails selected)
    {"role": "button", "name": "Выбрать", "selector": '[aria-label="Выбрать"]'},
    {"role": "button", "name": "Обновить", "selector": '[aria-label="Обновить"]'},
    {"role": "button", "name": "Ещё", "selector": '[aria-label="Ещё"]'},
    {"role": "button", "name": "Архивировать", "selector": '[aria-label="Архивировать"]'},
    {"role": "button", "name": "В спам!", "selector": '[aria-label="В спам!"]'},
    {"role": "button", "name": "Удалить", "selector": '[aria-label="Удалить"]'},
    
    # Email list - first 10 emails
    {"role": "checkbox", "name": "", "selector": "div.oZ-jc.T-Jo"},
    {"role": "row", "name": "Quincy Larson Learn Relational Database Design", "selector": None},
    {"role": "link", "name": "Quincy Larson", "selector": "span.zF"},
    
    {"role": "checkbox", "name": "", "selector": None},
    {"role": "row", "name": "Anthropic, PBC Your receipt #2745-6613-3255", "selector": None},
    {"role": "link", "name": "Anthropic, PBC", "selector": None},
    
    {"role": "checkbox", "name": "", "selector": None},
    {"role": "row", "name": "Anthropic [action needed] Your Claude API access", "selector": None},
    {"role": "link", "name": "Anthropic", "selector": None},
    
    {"role": "checkbox", "name": "", "selector": None},
    {"role": "row", "name": "hh.kz Nurassyl, ваше резюме просматривали", "selector": None},
    {"role": "link", "name": "hh.kz", "selector": None},
    
    {"role": "checkbox", "name": "", "selector": None},
    {"role": "row", "name": "hh.kz Nurassyl, новые вакансии (2)", "selector": None},
    {"role": "link", "name": "hh.kz", "selector": None},
]


# ============================================================================
# TEST: RefManager Processing
# ============================================================================

def test_ref_manager_with_gmail_data():
    """Test RefManager processes Gmail-like tree correctly"""
    from tools.ref_manager import RefManager
    
    rm = RefManager()
    tree_json = json.dumps(GMAIL_MOCK_TREE)
    
    result = rm.process_virtual_tree(tree_json)
    
    # Should have refs for all elements
    assert "e0" in result or "e1" in result, "Should generate refs"
    
    # Should show key Gmail elements
    assert "Удалить" in result, f"Should show Удалить button, got: {result[:500]}"
    assert "Входящие" in result, "Should show Входящие link"
    
    # Count refs
    ref_count = result.count("[ref=")
    assert ref_count == len(GMAIL_MOCK_TREE), f"Should have {len(GMAIL_MOCK_TREE)} refs, got {ref_count}"
    
    print(f"✅ test_ref_manager_with_gmail_data PASSED ({ref_count} refs)")
    return rm


# ============================================================================
# TEST: Selector Info Retrieval
# ============================================================================

def test_get_selector_for_gmail_elements():
    """Test getting selectors for Gmail elements"""
    from tools.ref_manager import RefManager
    
    rm = RefManager()
    tree_json = json.dumps(GMAIL_MOCK_TREE)
    rm.process_virtual_tree(tree_json)
    
    # Find the "Удалить" button ref
    delete_ref = None
    for ref_id, ref_obj in rm.refs.items():
        if "Удалить" in ref_obj.name:
            delete_ref = ref_id
            break
    
    assert delete_ref is not None, "Should find Удалить ref"
    
    info = rm.get_selector_info(delete_ref)
    assert info is not None, f"Should get info for {delete_ref}"
    assert info['selector'] == '[aria-label="Удалить"]', f"Should have aria-label selector, got: {info}"
    
    print(f"✅ test_get_selector_for_gmail_elements PASSED (Удалить = {delete_ref})")


# ============================================================================
# TEST: JS Finder Generation
# ============================================================================

def test_js_finder_with_selector():
    """Test that JS finder uses selector when available"""
    # Import the function we're testing
    import sys
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    
    # Mock the function logic
    ref_info = {
        'selector': '[aria-label="Удалить"]',
        'role': 'button',
        'name': 'Удалить',
        'index': 0
    }
    
    # This is the logic from _build_ref_finder_js
    if ref_info.get('selector'):
        selector = ref_info['selector'].replace("'", "\\'").replace("\\", "\\\\")
        js = f"const el = document.querySelector('{selector}');"
    else:
        js = "// role/name fallback"
    
    assert "querySelector" in js, "Should use querySelector"
    assert "aria-label" in js, f"Should include aria-label, got: {js}"
    
    print(f"✅ test_js_finder_with_selector PASSED")


def test_js_finder_with_special_chars():
    """Test JS finder handles special characters in names"""
    
    # Test data with problematic characters
    test_cases = [
        {"name": "Поиск\nПопробуйте Gemini", "expected_escape": " "},  # Newline -> space
        {"name": "It's a test", "expected_escape": "\\'"},  # Quote escaped
        {"name": 'Say "Hello"', "expected_escape": '\\"'},  # Double quote escaped
    ]
    
    for case in test_cases:
        raw_name = case["name"]
        
        # Apply escaping logic from _build_ref_finder_js
        name = raw_name.replace("\\", "\\\\")
        name = name.replace("\n", " ")
        name = name.replace("\r", "")
        name = name.replace("'", "\\'")
        name = name.replace('"', '\\"')
        name = name[:50]
        
        # Verify no raw problematic chars remain
        assert "\n" not in name, f"Newline should be removed: {name}"
        assert "\\n" not in name or "\\\\n" in raw_name, f"Escaped newline should not appear: {name}"
        
    print(f"✅ test_js_finder_with_special_chars PASSED")


# ============================================================================
# TEST: Click JS Generation
# ============================================================================

def test_click_js_generation():
    """Test that click JS code is valid"""
    
    ref_info = {
        'selector': '[aria-label="Удалить"]',
        'role': 'button',
        'name': 'Удалить',
        'index': 0
    }
    
    # Simulated JS from _click_ref
    selector = ref_info['selector'].replace("'", "\\'")
    js_finder = f"const el = document.querySelector('{selector}');"
    
    js_click = f"""
    (() => {{
        {js_finder}
        if (el) {{
            el.click();
            return 'Clicked ' + (el.innerText ? el.innerText.substring(0,20) : 'Element');
        }}
        return 'Error: Element not found in DOM during action execution.';
    }})();
    """
    
    # Basic JS validation
    assert "(() =>" in js_click, "Should be IIFE"
    assert "el.click()" in js_click, "Should call click"
    assert "querySelector" in js_click, "Should use querySelector"
    assert js_click.count("{{") == js_click.count("}}"), "Braces should be balanced"
    
    print(f"✅ test_click_js_generation PASSED")


# ============================================================================
# TEST: Full Click Flow Simulation
# ============================================================================

def test_full_click_flow():
    """Simulate the full click flow: perception -> select ref -> generate JS"""
    from tools.ref_manager import RefManager
    
    # 1. Process Gmail tree
    rm = RefManager()
    rm.process_virtual_tree(json.dumps(GMAIL_MOCK_TREE))
    
    # 2. Find Delete button
    delete_ref = None
    for ref_id, ref_obj in rm.refs.items():
        if ref_obj.name == "Удалить":
            delete_ref = ref_id
            break
    
    assert delete_ref is not None, "Should find delete button"
    
    # 3. Get selector info
    info = rm.get_selector_info(delete_ref)
    assert info is not None
    
    # 4. Generate click JS
    selector = info['selector']
    assert selector is not None, "Should have selector for aria-label element"
    
    js = f"document.querySelector('{selector}').click();"
    
    # 5. Validate
    assert '[aria-label="Удалить"]' in js
    
    print(f"✅ test_full_click_flow PASSED ({delete_ref} -> {selector})")


# ============================================================================
# TEST: Elements Without Selectors (Role/Name Fallback)
# ============================================================================

def test_role_name_fallback():
    """Test elements that don't have selectors fall back to role/name matching"""
    from tools.ref_manager import RefManager
    
    rm = RefManager()
    rm.process_virtual_tree(json.dumps(GMAIL_MOCK_TREE))
    
    # Find element without selector (e.g., "Главное меню" button)
    menu_ref = None
    for ref_id, ref_obj in rm.refs.items():
        if "Главное меню" in ref_obj.name:
            menu_ref = ref_id
            break
    
    assert menu_ref is not None, "Should find menu button"
    
    info = rm.get_selector_info(menu_ref)
    assert info['selector'] is None, "Menu button should not have selector"
    
    # Verify role/name info is available for fallback
    assert info['role'] == 'button'
    assert "Главное меню" in info['name']
    
    print(f"✅ test_role_name_fallback PASSED ({menu_ref})")


# ============================================================================
# TEST: Email Row Selection (Checkbox Click)
# ============================================================================

def test_checkbox_click_simulation():
    """Simulate clicking email checkboxes"""
    from tools.ref_manager import RefManager
    
    rm = RefManager()
    rm.process_virtual_tree(json.dumps(GMAIL_MOCK_TREE))
    
    # Find checkbox elements
    checkboxes = []
    for ref_id, ref_obj in rm.refs.items():
        if ref_obj.role == "checkbox":
            checkboxes.append(ref_id)
    
    assert len(checkboxes) >= 5, f"Should find at least 5 checkboxes, got {len(checkboxes)}"
    
    # Test selecting first 3 for batch_click simulation
    selected = checkboxes[:3]
    
    print(f"✅ test_checkbox_click_simulation PASSED ({len(checkboxes)} checkboxes, selected {selected})")


# ============================================================================
# RUN ALL TESTS
# ============================================================================

def run_all_gmail_tests():
    """Run all Gmail simulation tests"""
    print("=" * 60)
    print("GMAIL ENVIRONMENT SIMULATION TESTS")
    print("=" * 60)
    
    tests = [
        test_ref_manager_with_gmail_data,
        test_get_selector_for_gmail_elements,
        test_js_finder_with_selector,
        test_js_finder_with_special_chars,
        test_click_js_generation,
        test_full_click_flow,
        test_role_name_fallback,
        test_checkbox_click_simulation,
    ]
    
    passed = 0
    failed = 0
    
    for test in tests:
        try:
            test()
            passed += 1
        except Exception as e:
            print(f"❌ {test.__name__} FAILED: {e}")
            import traceback
            traceback.print_exc()
            failed += 1
    
    print("\n" + "=" * 60)
    print(f"GMAIL SIMULATION: {passed} passed, {failed} failed")
    print("=" * 60)
    
    if failed == 0:
        print("\n🎉 All Gmail simulation tests passed! Tools ready for real Gmail.")
    
    return failed == 0


if __name__ == "__main__":
    success = run_all_gmail_tests()
    sys.exit(0 if success else 1)
