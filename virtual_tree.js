import json
from dataclasses import dataclass
from typing import Dict, List, Optional, Set

@dataclass
class VirtualRef:
    ref_id: str      # e.g. "e1"
    role: str        # e.g. "button"
    name: str        # e.g. "Submit"
    selector: Optional[str] = None # e.g. "#submit-btn" or None (use Role+Name+Index)
    index: int = 0   # nth match for (role, name)

class RefManager:
    """
    Manages the lifecycle of Virtual References.
    Converts raw DOM nodes (from JS) into a stable Accessibility Tree string.
    Maps short IDs (@e1) to Playwright/Puppeteer locators.
    """
    
    def __init__(self):
        self.refs: Dict[str, VirtualRef] = {}
        self.ref_counter = 0

    def reset(self):
        self.refs = {}
        self.ref_counter = 0

    def _next_ref(self) -> str:
        self.ref_counter += 1
        return f"e{self.ref_counter}"

    def process_virtual_tree(self, json_tree: str) -> str:
        """
        Ingests the JSON list from virtual_tree.js and produces:
        1. A formatted Accessibility Tree string for the LLM.
        2. Populates self.refs with mapping logic.
        """
        try:
            nodes = json.loads(json_tree)
        except json.JSONDecodeError:
            return "Error: Invalid JSON tree from browser."

        self.reset()
        
        # Track counts for (role, name) to assign indices
        # Key: "role:name" -> Count
        counts: Dict[str, int] = {}
        
        tree_lines = []
        
        for node in nodes:
            role = node.get('role', 'generic')
            name = node.get('name', '')
            selector = node.get('selector')
            
            # Key for ambiguity resolution
            key = f"{role}:{name}"
            idx = counts.get(key, 0)
            counts[key] = idx + 1
            
            # Generate Ref ID
            ref_id = self._next_ref()
            
            # Store logic
            self.refs[ref_id] = VirtualRef(
                ref_id=ref_id,
                role=role,
                name=name,
                selector=selector,
                index=idx
            )
            
            # Build string line
            # - button "Submit" [ref=e1]
            line = f"- {role}"
            if name:
                line += f' "{name}"'
            line += f" [ref={ref_id}]"
            
            tree_lines.append(line)
            
        return "\n".join(tree_lines)

    def get_ref(self, ref_id_or_str: str) -> Optional[VirtualRef]:
        """
        Resolves 'e1', '@e1', or 'ref=e1' to the VirtualRef object.
        """
        # Clean string
        clean = ref_id_or_str.strip()
        if clean.startswith("@"):
            clean = clean[1:]
        elif clean.startswith("ref="):
            clean = clean[4:]
            
        return self.refs.get(clean)

    def get_selector_info(self, ref_id_or_str: str) -> Dict:
        """
        Returns the dictionary needed by browser_tools to execute the action.
        """
        ref = self.get_ref(ref_id_or_str)
        if not ref:
            return None
            
        return {
            "type": "ref",
            "role": ref.role,
            "name": ref.name,
            "index": ref.index,
            "selector": ref.selector
        }
