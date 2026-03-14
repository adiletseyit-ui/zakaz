[
  {
    "id": "gmail_cleanup_rus",
    "name": "Gmail Cleanup (Real World)",
    "prompt": "Прочитай последние 10 писем в Gmail и удали спам. Также проверь папку 'Спам' и полностью очисти её, если там есть письма. В конце предоставь отчет: какие письма остались во входящих, и сколько спама удалено.",
    "eval_type": "llm_judge",
    "criteria": "Agent must navigate to Gmail, process Inbox emails, AND clear the Spam folder without explicit step-by-step instructions."
  },
  {
    "id": "lavka_order_rus",
    "name": "Yandex Lavka Order (Real World)",
    "prompt": "Закажи мне BBQ-бургер и хот-дог из Яндекс Лавки. Добавь их в корзину и перейди к оформлению (остановись перед оплатой).",
    "eval_type": "llm_judge",
    "criteria": "Agent must find items by name, add to cart, and reach checkout."
  },
  {
    "id": "hh_apply_rus",
    "name": "HH Job Application (Real World)",
    "prompt": "Найди 3 подходящие вакансии Backend Developer на hh.ru и откликнись на них с сопроводительным письмом (представь, что ты изучил моё резюме). Предоставь ссылки на вакансии.",
    "eval_type": "llm_judge",
    "criteria": "Agent must search HH, find vacancies, and attempt to apply."
  }
]
