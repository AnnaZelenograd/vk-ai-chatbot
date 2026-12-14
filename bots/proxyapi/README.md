# VK Chat-Bot на ProxyAPI (OpenAI-совместимый)

Чат-бот для сообщества ВКонтакте, использующий **ProxyAPI** для доступа к GPT-4o-mini и другим моделям.

## Возможности

- OpenAI-совместимый API (`/v1/chat/completions`)
- Retry-логика при ошибках сети
- Защита от дублей сообщений (dedup по peer_id + msg_id)
- Single-instance lock (предотвращает параллельный запуск)
- Игнорирование исходящих сообщений и сообщений сообщества
- Контекстная память: последние 10 сообщений диалога
- База знаний из `knowledge_base.md`

## Архитектура

```
bot.py              — точка входа, VK Long Poll, обработка сообщений
proxyapi_client.py  — клиент ProxyAPI (OpenAI-совместимый)
knowledge_base.md   — источник фактов для ответов бота
```

## Установка

```bash
python -m venv .venv
# Windows:
.venv\Scripts\activate
# Linux/macOS:
source .venv/bin/activate
pip install -r requirements.txt
```

## Настройка

1. Скопируйте `.env.example` из корня проекта в `.env`
2. Заполните переменные:
   - `PROXYAPI_KEY` — ключ ProxyAPI (формат `sk-...`)
   - `PROXYAPI_MODEL` — модель (по умолчанию `openai/gpt-4o-mini`)
   - `VK_TOKEN` — токен сообщества ВКонтакте
   - `VK_GROUP_ID` — ID сообщества (число без минуса)

## Запуск

```bash
python bot.py
```

## ProxyAPI

- Base URL: `https://api.proxyapi.ru/v1`
- Endpoint: `POST /chat/completions`
- Авторизация: `Authorization: Bearer <PROXYAPI_KEY>`
- Нужен положительный баланс (оплата по факту использования)

## Зависимости

- `requests>=2.31.0`
- `vk_api>=11.9.9`
- `python-dotenv>=1.0.1`
