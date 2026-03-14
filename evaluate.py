/**
 * virtual_tree.js
 * 
 * Scans the DOM for interactive elements IN VIEWPORT and returns a lightweight JSON tree.
 * Limited to 100 elements to prevent truncation.
 */
(() => {
    const MAX_ELEMENTS = 100;
    
    const INTERACTIVE_ROLES = new Set([
        'button', 'link', 'textbox', 'checkbox', 'radio', 'combobox', 'listbox', 
        'menuitem', 'option', 'searchbox', 'slider', 'spinbutton', 'switch', 'tab', 
        'treeitem', 'gridcell'
    ]);

    function isInViewport(el) {
        const rect = el.getBoundingClientRect();
        return (
            rect.top < window.innerHeight &&
            rect.bottom > 0 &&
            rect.left < window.innerWidth &&
            rect.right > 0
        );
    }

    function isVisible(el) {
        const style = window.getComputedStyle(el);
        return style.display !== 'none' && 
               style.visibility !== 'hidden' && 
               style.opacity !== '0' &&
               el.offsetWidth > 0 && 
               el.offsetHeight > 0;
    }

    function getName(el) {
        const raw = (
            el.getAttribute('aria-label') || 
            el.getAttribute('placeholder') || 
            el.getAttribute('title') || 
            (el.innerText || "").substring(0, 50)
        );
        return raw.replace(/\\s+/g, ' ').trim().substring(0, 50);
    }

    function getRole(el) {
        const explicitRole = el.getAttribute('role');
        if (explicitRole) return explicitRole.toLowerCase();
        
        const tag = el.tagName.toLowerCase();
        if (tag === 'a' && el.hasAttribute('href')) return 'link';
        if (tag === 'button') return 'button';
        if (tag === 'input') {
            const type = el.getAttribute('type') || 'text';
            if (['button', 'submit', 'reset'].includes(type)) return 'button';
            if (['checkbox', 'radio'].includes(type)) return type;
            return 'textbox';
        }
        if (tag === 'select') return 'combobox';
        if (tag === 'textarea') return 'textbox';
        return 'generic';
    }

    function buildSelector(el) {
        // Priority 1: ID (if stable)
        if (el.id && !/\d{5,}/.test(el.id) && !el.id.startsWith(':')) {
            return '#' + CSS.escape(el.id);
        }
        
        // Priority 2: data-testid / data-qa
        const testIds = ['data-testid', 'data-test-id', 'data-qa'];
        for (const attr of testIds) {
            if (el.hasAttribute(attr)) {
                return '[' + attr + '="' + el.getAttribute(attr) + '"]';
            }
        }
        
        // Priority 3: Unique aria-label
        const ariaLabel = el.getAttribute('aria-label');
        if (ariaLabel && ariaLabel.length < 50) {
            const escaped = ariaLabel.replace(/"/g, '\\"');
            return '[aria-label="' + escaped + '"]';
        }
        
        // Priority 4: Tag + class combo (for common elements)
        const tag = el.tagName.toLowerCase();
        const classes = Array.from(el.classList).filter(c => !c.includes(':') && !/\d{4,}/.test(c)).slice(0, 2);
        if (classes.length > 0) {
            return tag + '.' + classes.join('.');
        }
        
        // Fallback: null (will use role/name matching)
        return null;
    }

    const elements = document.querySelectorAll('a, button, input, select, textarea, [role], [tabindex], [onclick]');
    const nodes = [];

    for (const el of elements) {
        if (nodes.length >= MAX_ELEMENTS) break;
        
        if (!isVisible(el)) continue;
        if (!isInViewport(el)) continue;
        
        const role = getRole(el);
        const name = getName(el);
        
        const isInteractive = INTERACTIVE_ROLES.has(role) || 
                              (el.getAttribute('tabindex') && el.getAttribute('tabindex') !== '-1');

        if (isInteractive || (name.length > 0 && role !== 'generic')) {
            nodes.push({
                role: role,
                name: name,
                selector: buildSelector(el)
            });
        }
    }

    return JSON.stringify(nodes);
})();

