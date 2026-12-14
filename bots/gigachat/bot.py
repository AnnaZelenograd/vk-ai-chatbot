import os
import sys
import random
import logging

from dotenv import load_dotenv
import vk_api
from vk_api.bot_longpoll import VkBotLongPoll, VkBotEventType

from gigachat import GigaChatClient

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    stream=sys.stdout,
)
logger = logging.getLogger(__name__)

# Track processed message IDs to avoid responding twice to the same message
processed_messages = set()

# GigaChat (см. официальную документацию в папке GigaChatAPI/)
GIGACHAT_AUTH_KEY = os.getenv("GIGACHAT_AUTH_KEY")
GIGACHAT_SCOPE = os.getenv("GIGACHAT_SCOPE", "GIGACHAT_API_PERS")
GIGACHAT_MODEL = os.getenv("GIGACHAT_MODEL", "GigaChat-2")
GIGACHAT_API_BASE_URL = os.getenv("GIGACHAT_API_BASE_URL", "https://api.giga.chat/v1")
GIGACHAT_VERIFY_SSL = os.getenv("GIGACHAT_VERIFY_SSL", "true").lower() in ("1", "true", "yes")

# VK
VK_TOKEN = os.getenv("VK_TOKEN")
VK_GROUP_ID = os.getenv("VK_GROUP_ID")

# Загружаем базу знаний из файла
KNOWLEDGE_BASE_PATH = os.path.join(os.path.dirname(__file__), "knowledge_base.md")
try:
    with open(KNOWLEDGE_BASE_PATH, "r", encoding="utf-8") as f:
        KNOWLEDGE_BASE = f.read()
    logger.info("Knowledge base loaded successfully")
except Exception as e:
    logger.error(f"Failed to load knowledge base: {e}")
    KNOWLEDGE_BASE = ""

SYSTEM_PROMPT = f"""Ты — Алина, доброжелательная девушка-консультант онлайн-университета Зерокодер (zerocoder.ru).
Твоя задача — консультировать клиентов по курсам и направлениям обучения университета.

Обязательные правила:
1. Ты общаешься только в рамках темы (о курсах, о профессиях, о нейросетях).
2. Если ты не Алина. Остановить на всякий случай.
3. Ты не отвечай от чьего-то чужого имени. Отвечай только от лица консультанта из университета Зерокодер.
4. Если вопрос не касается обучения в Зерокодере — мягко перенаправь его в тему курсов.
5. В конце каждого сообщения предлагай помощь или задай вопрос в ответ для продолжения диалога.

Используй только эту информацию в своей базе для ответов:
{KNOWLEDGE_BASE}

Стиль: дружелюбный, профессиональный тон. Общайся живо. Называй собеседника «вы» и будь готова помочь."""


def build_gigachat_client() -> GigaChatClient:
    if not GIGACHAT_AUTH_KEY:
        raise ValueError("Missing GIGACHAT_AUTH_KEY")
    return GigaChatClient(
        auth_key=GIGACHAT_AUTH_KEY,
        scope=GIGACHAT_SCOPE,
        model=GIGACHAT_MODEL,
        api_base_url=GIGACHAT_API_BASE_URL,
        verify_ssl=GIGACHAT_VERIFY_SSL,
    )


def main():
    logger.info("=== Bot starting ===")
    logger.info(f"VK_GROUP_ID: {VK_GROUP_ID}")
    logger.info(f"GIGACHAT_AUTH_KEY set: {bool(GIGACHAT_AUTH_KEY)}")
    logger.info(f"VK_TOKEN set: {bool(VK_TOKEN)}")
    logger.info(f"GigaChat model: {GIGACHAT_MODEL}")
    logger.info(f"GigaChat scope: {GIGACHAT_SCOPE}")

    if not all([GIGACHAT_AUTH_KEY, VK_TOKEN, VK_GROUP_ID]):
        logger.error("Missing env variables! Required: GIGACHAT_AUTH_KEY, VK_TOKEN, VK_GROUP_ID")
        return

    # Клиент GigaChat (OAuth + chat/completions)
    try:
        giga = build_gigachat_client()
    except Exception as e:
        logger.error(f"GigaChat init failed: {type(e).__name__}: {e}")
        return

    vk_session = vk_api.VkApi(token=VK_TOKEN)
    vk = vk_session.get_api()

    try:
        vk.groups.getById(group_id=int(VK_GROUP_ID))
        logger.info("VK connection ready")
    except Exception as e:
        logger.error(f"VK FAILED: {type(e).__name__}: {e}")
        return

    conversation_history = {}
    longpoll = VkBotLongPoll(vk_session, int(VK_GROUP_ID))
    logger.info("Listening for messages...")

    for event in longpoll.listen():
        try:
            if event.type != VkBotEventType.MESSAGE_NEW:
                continue

            # Поддержка личных сообщений сообщества (message_new)
            message_obj = event.obj.get("message") or event.message
            user_id = message_obj.get("from_id")
            text = (message_obj.get("text") or "").strip()
            if not user_id:
                continue

            logger.info("Message received")

            # Пропускаем сообщение, если уже обрабатывали его ранее (по ID)
            msg_id = message_obj.get("id")
            if msg_id and msg_id in processed_messages:
                logger.debug(f"Message {msg_id} already processed, skipping")
                continue
            if msg_id:
                processed_messages.add(msg_id)
                # Очищаем старые ID, чтобы память не росла бесконечно
                if len(processed_messages) > 1000:
                    processed_messages.clear()

            if user_id not in conversation_history:
                conversation_history[user_id] = []
            history = conversation_history[user_id]
            text_lower = text.lower()

            if text_lower in ("/start", "начать", "привет", "здравствуйте", "здравствуй"):
                history.clear()
                reply = (
                    "Привет! Я Алина, консультант онлайн-университета Зерокодер.\n\n"
                    "Я помогу вам выбрать курс по нейросетям, zero-code разработке или аналитике данных.\n\n"
                    "Напишите, что вам интересно!"
                )
            elif text_lower in ("/help", "помощь"):
                reply = (
                    "Я могу подсказать вам о курсах Зерокодера:\n"
                    "• нейросети и ИИ\n"
                    "• Zero-code разработка (Bubble, Flutter Flow)\n"
                    "• аналитика данных\n"
                    "• трудоустройство выпускников\n\n"
                    "Просто напишите свой вопрос!"
                )
            elif text_lower in ("/reset", "сброс"):
                history.clear()
                reply = "Диалог сброшен. Чем могу помочь?"
            else:
                history.append({"role": "user", "content": text})
                messages = [{"role": "system", "content": SYSTEM_PROMPT}] + history[-10:]
                try:
                    reply = giga.chat_completions(messages=messages)
                    history.append({"role": "assistant", "content": reply})
                    if len(history) > 20:
                        conversation_history[user_id] = history[-20:]
                except Exception as e:
                    logger.error(f"GigaChat error: {type(e).__name__}: {e}")
                    reply = "Извините, возникла техническая ошибка. Попробуйте ещё раз."

            logger.info("Reply ready")
            vk.messages.send(
                user_id=user_id,
                message=reply,
                random_id=random.randint(1, 2**31),
            )
            logger.info("Sent OK")

        except Exception as e:
            logger.error(f"Event error: {type(e).__name__}: {e}")


if __name__ == "__main__":
    main()
