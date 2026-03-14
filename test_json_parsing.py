# 🤖 Autonomous Browser Agent (Python + MCP)

**Полностью автономный AI-агент**, управляющий локальным браузером Chrome через Model Context Protocol (MCP) для выполнения сложных многошаговых задач.

![License](https://img.shields.io/badge/license-MIT-blue.svg)
![Python](https://img.shields.io/badge/python-3.10+-blue.svg)
![Status](https://img.shields.io/badge/status-active-success.svg)

---

## 🚀 Возможности

Этот агент спроектирован как **Senior Software Engineer**, способный самостоятельно принимать решения, исправлять ошибки и адаптироваться к изменяющемся условиям.

*   **Полная автономность (Pure ReAct)**: Агент не использует жесткие сценарии (scripts). Он анализирует DOM, принимает решения и действует (Think → Plan → Act → Observe).
*   **Умная навигация**: Самостоятельно исследует структуру сайта, находит меню, использует поиск и переключается между вкладками.
*   **Визуальный Дебаггер**: Встроенный веб-интерфейс (Dashboard) для наблюдения за мыслями агента и логами в реальном времени.
*   **Устойчивость (Resilience)**:
    *   Автоматическое восстановление при ошибках (Retry/Fallback).
    *   Защита от зацикливания (Loop Detection).
    *   Обработка Rate Limits с переключением на более дешевые модели.
*   **Безопасность**: "Human-in-the-loop" для деструктивных действий (удаление писем, оплата).

---

## 🏗 Архитектура

Проект построен на микросервисной архитектуре с использованием современных протоколов.

### Компоненты

1.  **Main Agent (Orchestrator)** (`agent_core.py`):
    *   Мозг системы на базе **Claude 3.5 Sonnet**.
    *   Реализует цикл ReAct.
    *   Управляет памятью и контекстом.

2.  **MCP Client** (`utils/mcp_client.py`):
    *   Клиент для взаимодействия с [Model Context Protocol](https://modelcontextprotocol.io/).
    *   Подключается к `@modelcontextprotocol/server-puppeteer` (Node.js) через stdio.

3.  **Daemon Server** (`server.py`):
    *   **FastAPI** приложение.
    *   Предоставляет Web UI (`http://localhost:8000`).
    *   WebSocket сервер для трансляции логов в реальном времени.

4.  **Browser Tools** (`tools/browser_tools.py`):
    *   Набор инструментов: `click`, `type`, `navigate`, `scroll`.
    *   Умная логика кликов: Native -> Coordinates -> JS Injection.

5.  **DOM Sub-Agent** (`tools/dom_subagent.py`):
    *   Специализированный агент (Claude Haiku) для поиска сложных элементов по описанию ("Search over Dump").

---

## 🛠 Установка и Запуск

### Предварительные требования
*   Python 3.10+
*   Node.js & npm (для MCP сервера)
*   Google Chrome
*   Anthropic API Key

### Шаг 1: Клонирование
```bash
git clone https://github.com/Shauenov/Browser-agennt.git
cd Browser-agennt
```

### Шаг 2: Настройка окружения
Создайте виртуальное окружение и установите зависимости:
```bash
python -m venv venv
# Windows
venv\Scripts\activate
# Linux/Mac
source venv/bin/activate

pip install -r requirements.txt
```

### Шаг 3: Переменные среды
Создайте файл `.env` в корне проекта:
```env
ANTHROPIC_API_KEY=sk-ant-api03-...
ANTHROPIC_MODEL=claude-3-5-sonnet-20241022
PUPPETEER_HEADLESS=false
PUPPETEER_SLOW_MO=50
```

### Шаг 4: Запуск
Запустите сервер с агентом:
```bash
python server.py
```

Откройте браузер по адресу: **[http://localhost:8000](http://localhost:8000)**

---

## 🖥 Использование

### Через Web Dashboard
1.  Откройте [http://localhost:8000](http://localhost:8000).
2.  Введите задачу в текстовое поле.
3.  Нажмите **Start Agent**.
4.  Следите за логами и мыслями агента в правой панели.

### Примеры задач
*   *"Зайди на gmail.com, найди письма от 'Uber' и удали их."*
*   *"Найди на hh.ru вакансии Python разработчика и сохрани их список."*
*   *"Закажи чизбургер в Яндекс Лавке."*

---

## 📂 Структура проекта

```
browser-agent/
├── agent_core.py       # Основная логика агента (ReAct loop)
├── main.py             # CLI точка входа (legacy)
├── server.py           # Web Dashboard & Daemon
├── tools/
│   ├── browser_tools.py # Инструменты управления браузером
│   └── dom_subagent.py  # AI-поиск элементов
├── utils/
│   ├── mcp_client.py    # Клиент Model Context Protocol
│   └── logger.py        # Логгер с поддержкой WebSocket
├── config/
│   └── system_prompts.py # Промпты и инструкции
└── static/             # Frontend ассеты (если есть)
```

---

## 🤝 Вклад в проект

Мы приветствуем Pull Requests! Пожалуйста, следуйте стилю кода и добавляйте тесты для новых функций.

1.  Fork the repo
2.  Create your feature branch (`git checkout -b feature/amazing-feature`)
3.  Commit your changes (`git commit -m 'Add some amazing feature'`)
4.  Push to the branch (`git push origin feature/amazing-feature`)
5.  Open a Pull Request
