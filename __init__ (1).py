[
    {
        "id": "wiki_fact",
        "name": "Wikipedia Fact Retrieval",
        "description": "Search Wikipedia and extract a specific fact.",
        "prompt": "Go to wikipedia.org, search for 'Capybara', and find its 'Scientific name' in the infobox. Return ONLY the scientific name.",
        "eval_type": "string_match",
        "expected_substrings": ["Hydrochoerus hydrochaeris"]
    },
    {
        "id": "login_flow",
        "name": "Authentication Flow",
        "description": "Perform a login action on a test site.",
        "prompt": "Navigate to 'https://the-internet.herokuapp.com/login'. Enter username 'tomsmith' and password 'SuperSecretPassword!'. Click the Login button. Tell me the text of the green banner message you see after logging in.",
        "eval_type": "string_match",
        "expected_substrings": ["You logged into a secure area"]
    },
    {
        "id": "search_summary",
        "name": "Search and Summarize (LLM Judge)",
        "description": "Find information and summarize it, requiring judgment.",
        "prompt": "Search on google or bing for 'latest version of Python release date'. Tell me the version number and the exact release date of the most recent major stable version.",
        "eval_type": "llm_judge",
        "criteria": "The response must include a Python version number (like 3.12 or 3.13) and a specific date (Year-Month-Day). It should match current reality."
    }
]
