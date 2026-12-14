# VK Chat-Bot на GigaChat (Сбер)

Чат-бот для сообщества ВКонтакте, использующий **GigaChat API** от Сбера для генерации ответов.

## Возможности

- OAuth-авторизация с автоматическим обновлением токена (~30 мин)
- Контекстная память: последние 10 сообщений диалога
- База знаний из `knowledge_base.md`
- Команды: `/start`, `/help`, `/reset`
- Защита от дублей сообщений (Long Poll retry)

## Архитектура

```
bot.py          — точка входа, VK Long Poll, обработка сообщений
gigachat.py     — клиент GigaChat API (OAuth + chat/completions)
knowledge_base.md — источник фактов для ответов бота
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
   - `GIGACHAT_AUTH_KEY` — ключ авторизации GigaChat
   - `GIGACHAT_SCOPE` — `GIGACHAT_API_PERS` (физлица) или `GIGACHAT_API_B2B`
   - `VK_TOKEN` — токен сообщества ВКонтакте
   - `VK_GROUP_ID` — ID сообщества (число без минуса)

## Запуск

```bash
python bot.py
```

## GigaChat API

- OAuth endpoint: `https://ngw.devices.sberbank.ru:9443/api/v2/oauth`
- Chat endpoint: `https://api.giga.chat/v1/chat/completions`
- Токен действует ~30 минут, обновляется автоматически
- Авторизация: `Authorization: Basic <GIGACHAT_AUTH_KEY>` + `RqUID` (uuid4)

## Зависимости

- `requests>=2.31.0`
- `vk_api>=11.9.9`
- `python-dotenv>=1.0.0`
