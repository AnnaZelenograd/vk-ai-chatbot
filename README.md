# VK AI Chatbot

AI-чат-бот для сообщества ВКонтакте на Python с поддержкой двух нейросетевых API (GigaChat и ProxyAPI), базой знаний и контекстной памятью диалога.

[![Python](https://img.shields.io/badge/Python-3.11+-blue.svg)](https://www.python.org/)
[![VK API](https://img.shields.io/badge/VK-Long%20Poll%20API-orange.svg)](https://dev.vk.com/)
[![GigaChat](https://img.shields.io/badge/GigaChat-API-green.svg)](https://developers.sber.ru/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

---

## О проекте

Бот подключается к сообществу ВКонтакте через **Bots Long Poll API**, принимает входящие сообщения пользователей, передаёт их в нейросеть (GigaChat или ProxyAPI) вместе с **базой знаний** и **историей диалога**, и отправляет ответ обратно в чат.

Проект включает **два независимых бота** с общим принципом работы, но разными бэкендами ИИ:

| Бот | ИИ-провайдер | Особенности |
|-----|-------------|-------------|
| `bots/gigachat/` | **GigaChat** (Сбер) | OAuth-авторизация, кэширование токена (~30 мин), русскоязычные модели |
| `bots/proxyapi/` | **ProxyAPI** (OpenAI-совместимый) | Доступ к GPT-4o-mini и другим моделям, retry-логика, защита от дублей |

## Возможности

- **Диалоговая память** — история из последних 10 сообщений передаётся в модель для контекста
- **База знаний** — `knowledge_base.md` служит источником фактов; бот отвечает только на основе неё
- **Системный промпт** — persona консультанта, правила поведения, ограничения по теме
- **Команды** — `/start`, `/help`, `/reset` для управления диалогом
- **Защита от дублей** — дедупликация сообщений по ID (Long Poll может повторять события)
- **Автоматическое обновление токена** — GigaChat OAuth-токен обновляется до истечения
- **Логирование** — подробные логи для диагностики
- **Single-instance lock** (ProxyAPI-бот) — предотвращает параллельный запуск двух экземпляров

## Структура проекта

```
vk-ai-chatbot/
├── README.md                        # Этот файл
├── LICENSE                          # MIT лицензия
├── .gitignore                       # Исключает секреты и служебные файлы
├── .env.example                     # Шаблон переменных окружения
│
├── bots/
│   ├── gigachat/                    # Бот на GigaChat API (Сбер)
│   │   ├── bot.py                   # Точка входа: VK Long Poll + GigaChat
│   │   ├── gigachat.py              # Клиент GigaChat (OAuth + chat/completions)
│   │   ├── knowledge_base.md        # База знаний для ответов
│   │   ├── requirements.txt         # Зависимости
│   │   └── README.md                # Документация бота
│   │
│   └── proxyapi/                    # Бот на ProxyAPI (OpenAI-совместимый)
│       ├── bot.py                   # Точка входа: VK Long Poll + ProxyAPI
│       ├── proxyapi_client.py       # Клиент ProxyAPI (chat/completions)
│       ├── knowledge_base.md        # База знаний для ответов
│       ├── requirements.txt         # Зависимости
│       └── README.md                # Документация бота
│
└── docs/
    └── screenshots/                 # Скриншоты и схемы проекта
        ├── structure.png            # Схема архитектуры
        ├── screenshot1.jpg          # Пример диалога
        ├── screenshot2.jpg
        ├── screenshot3.jpg
        └── окно_запуска.png         # Окно запуска бота
```

## Быстрый старт

### 1. Клонирование

```bash
git clone https://github.com/AnnaZelenograd/vk-ai-chatbot.git
cd vk-ai-chatbot
```

### 2. Настройка переменных окружения

```bash
cp .env.example .env
```

Откройте `.env` и заполните необходимые ключи (см. [Получение ключей](#получение-ключей)).

### 3. Установка зависимостей

Для бота на **GigaChat**:
```bash
cd bots/gigachat
python -m venv .venv
# Windows:
.venv\Scripts\activate
# Linux/macOS:
source .venv/bin/activate
pip install -r requirements.txt
```

Для бота на **ProxyAPI**:
```bash
cd bots/proxyapi
python -m venv .venv
# Windows:
.venv\Scripts\activate
# Linux/macOS:
source .venv/bin/activate
pip install -r requirements.txt
```

### 4. Запуск

```bash
# GigaChat-бот
cd bots/gigachat
python bot.py

# ProxyAPI-бот
cd bots/proxyapi
python bot.py
```

## Получение ключей

### VK Сообщество

1. Управление сообществом → **Сообщения** → включите «Сообщения сообщества»
2. Настройки → **Работа с API** → создайте ключ доступа (права: сообщения сообщества)
3. Настройки → **Работа с API** → **Long Poll API** → включите
4. В типах событий Long Poll включите `message_new`
5. ID сообщества: число без минуса (например, `123456` для `club123456`)

### GigaChat API

1. Зарегистрируйтесь на [developers.sber.ru](https://developers.sber.ru/)
2. Создайте проект и получите **Auth Key**
3. Выберите scope: `GIGACHAT_API_PERS` (физлица) или `GIGACHAT_API_B2B` (юрлица)

### ProxyAPI

1. Зарегистрируйтесь на [proxyapi.ru](https://proxyapi.ru/)
2. Личный кабинет → **Ключи API** → создайте ключ (формат `sk-...`)
3. Пополните баланс (оплата по факту использования)

## Как это работает

```
Пользователь VK → Long Poll API → bot.py
                                        │
                    ┌───────────────────┤
                    ▼                   ▼
             GigaChat Client      ProxyAPI Client
             (OAuth + chat)       (Bearer + chat)
                    │                   │
                    ▼                   ▼
              GigaChat API         ProxyAPI API
              (Сбер)               (OpenAI-совместимый)
                    │                   │
                    └─────────┬─────────┘
                              ▼
                        Ответ → VK API → Пользователь
```

1. **Приём сообщения** — `VkBotLongPoll` слушает события `message_new`
2. **Дедупликация** — проверка по ID сообщения (защита от повторов)
3. **Формирование контекста** — system prompt + база знаний + последние 10 сообщений
4. **Вызов ИИ** — передача контекста в GigaChat или ProxyAPI
5. **Отправка** — ответ модели отправляется пользователю через VK API

## Команды бота

| Команды | Действие |
|---------|----------|
| `/start`, `привет`, `начать` | Приветствие, сброс контекста |
| `/help`, `помощь` | Список возможностей |
| `/reset`, `сброс` | Очистка истории диалога |

## Стек технологий

| Технология | Назначение |
|-----------|-----------|
| **Python 3.11+** | Основной язык |
| **vk_api** | Работа с API ВКонтакте (Long Poll) |
| **requests** | HTTP-запросы к GigaChat / ProxyAPI |
| **python-dotenv** | Загрузка переменных окружения из `.env` |
| **GigaChat API** | Нейросеть от Сбера (OAuth 2.0) |
| **ProxyAPI** | OpenAI-совместимый API (GPT-4o-mini и др.) |

## Лицензия

Проект распространяется по лицензии [MIT](LICENSE).

---

Сделано с [Zerocoder University](https://zerocoder.ru) — университет зерокодинга и ИИ.
