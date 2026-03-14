from typing import List, Dict, Any

def get_agent_tools() -> List[Dict[str, Any]]:
    """Compact tool definitions optimized for token efficiency."""
    return [
        {
            "name": "navigate",
            "description": "Go to URL. Auto-handles http prefix.",
            "input_schema": {
                "type": "object",
                "properties": {"url": {"type": "string"}},
                "required": ["url"]
            }
        },
        {
            "name": "get_perception",
            "description": "REQUIRED before clicks. Returns element refs (e1, e2...).",
            "input_schema": {"type": "object", "properties": {}}
        },
        {
            "name": "click",
            "description": "Click element. Use element_id='e1' from perception.",
            "input_schema": {
                "type": "object",
                "properties": {
                    "element_id": {"type": "string", "description": "Ref like 'e1'"},
                    "target": {"type": "string", "description": "Fallback: text/selector"}
                }
            }
        },
        {
            "name": "batch_click",
            "description": "Click multiple elements at once. Faster than separate calls.",
            "input_schema": {
                "type": "object",
                "properties": {
                    "element_ids": {"type": "array", "items": {"type": "string"}, "description": "List of refs ['e1','e2']"}
                },
                "required": ["element_ids"]
            }
        },
        {
            "name": "type_text",
            "description": "Type into input field.",
            "input_schema": {
                "type": "object",
                "properties": {
                    "element_id": {"type": "string"},
                    "target": {"type": "string"},
                    "text": {"type": "string"}
                },
                "required": ["text"]
            }
        },
        {
            "name": "scroll",
            "description": "Scroll page.",
            "input_schema": {
                "type": "object",
                "properties": {
                    "direction": {"type": "string", "enum": ["up", "down"], "default": "down"},
                    "amount": {"type": "integer", "default": 1}
                }
            }
        },
        {
            "name": "wait",
            "description": "Wait. mode='time' (seconds) or 'condition' (text).",
            "input_schema": {
                "type": "object",
                "properties": {
                    "mode": {"type": "string", "default": "time"},
                    "value": {"type": "string"}
                },
                "required": ["value"]
            }
        },
        {
            "name": "go_back",
            "description": "Browser back button.",
            "input_schema": {"type": "object", "properties": {}}
        },
        {
            "name": "close_popups",
            "description": "Auto-dismiss cookie banners, modals, overlays.",
            "input_schema": {"type": "object", "properties": {}}
        },
        {
            "name": "perform_keyboard_action",
            "description": "Press key (Enter, Escape, Tab, etc).",
            "input_schema": {
                "type": "object",
                "properties": {"key": {"type": "string"}},
                "required": ["key"]
            }
        },
        {
            "name": "google_search",
            "description": "Search Google. Faster than navigate+type.",
            "input_schema": {
                "type": "object",
                "properties": {"query": {"type": "string"}},
                "required": ["query"]
            }
        },
        {
            "name": "scan_page",
            "description": "FAST: Scroll and capture all visible text. Use this for reading lists/emails instead of extract_content.",
            "input_schema": {
                "type": "object",
                "properties": {"max_scrolls": {"type": "integer", "default": 3}}
            }
        },
        {
            "name": "extract_content",
            "description": "SLOW (~10s): Structured extraction. Prefer scan_page or get_perception for speed.",
            "input_schema": {
                "type": "object",
                "properties": {
                    "instruction": {"type": "string"},
                    "schema": {"type": "string"}
                },
                "required": ["instruction"]
            }
        },
        {
            "name": "save_memory",
            "description": "Save info to scratchpad for later.",
            "input_schema": {
                "type": "object",
                "properties": {
                    "key": {"type": "string"},
                    "value": {"type": "string"}
                },
                "required": ["key", "value"]
            }
        },
        {
            "name": "click_sequence",
            "description": "Click multiple elements in order (e.g. select boxes THEN click delete). Prevents state loss.",
            "input_schema": {
                "type": "object",
                "properties": {
                    "element_ids": {"type": "array", "items": {"type": "string"}, "description": "Refs like ['e1','e2','e5']"}
                },
                "required": ["element_ids"]
            }
        }
    ]


