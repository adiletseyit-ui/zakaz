# Browser Agent Tests

This directory contains unit tests for the browser agent tools.

## Running Tests

```bash
# Run all tests
cd "c:\Users\user\OneDrive\Рабочий стол\browser-agent (1)"
python tests/test_tools.py

# Or with pytest (if installed)
python -m pytest tests/ -v
```

## Test Coverage

| Category | Tests |
|----------|-------|
| JSON Extraction | 3 tests |
| RefManager | 3 tests |
| Tool Dispatch | 2 tests |
| Tool Definitions | 2 tests |
| Keyboard Actions | 1 test |
| Close Popups | 1 test |
| Batch Click | 1 test |
| System Prompt | 1 test |

**Total: 14 tests**
