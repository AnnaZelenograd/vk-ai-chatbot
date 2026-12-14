import os
import sys
import random
import logging
import atexit
import socket

from dotenv import load_dotenv
import vk_api
from vk_api.bot_longpoll import VkBotLongPoll, VkBotEventType

from proxyapi_client import ProxyAPIClient

# Load .env next to this file, regardless of the current working directory.
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
load_dotenv(os.path.join(BASE_DIR, ".env"))

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    stream=sys.stdout,
)
logger = logging.getLogger(__name__)

# Track processed message IDs to avoid duplicate replies on Long Poll retries.
processed_messages: set[int] = set()

# ProxyAPI (см. Документация_ProxyAPI.docx в папке проекта)
PROXYAPI_KEY = os.getenv("PROXYAPI_KEY", "").strip()
PROXYAPI_MODEL = os.getenv("PROXYAPI_MODEL", "openai/gpt-4o-mini").strip()
PROXYAPI_BASE_URL = os.getenv("PROXYAPI_BASE_URL", "https://api.proxyapi.ru/v1").strip()

# VK community
VK_TOKEN = os.getenv("VK_TOKEN", "").strip()
VK_GROUP_ID = os.getenv("VK_GROUP_ID", "").strip()

# Knowledge base
KNOWLEDGE_BASE_PATH = os.path.join(BASE_DIR, "knowledge_base.md")
try:
    with open(KNOWLEDGE_BASE_PATH, "r", encoding="utf-8") as f:
        KNOWLEDGE_BASE = f.read()
    logger.info("Knowledge base loaded successfully (%s chars)", len(KNOWLEDGE_BASE))
except Exception as e:
    logger.error("Failed to load knowledge base: %s", e)
    KNOWLEDGE_BASE = ""

SYSTEM_PROMPT = f"""Ты — добрый, профессиональный консультант онлайн-университета Zerocoder (zerocoder.ru).
Твоя задача — отвечать на вопросы клиентов о курсах, программах и об университете.

Правила:
1. Отвечай только по теме: школа, курсы, обучение, компания Zerocoder.
2. Отвечай ТОЛЬКО на основе базы знаний ниже. Если в базе знаний нет точного ответа — честно скажи, что этой информации нет в базе, и предложи уточнить у команды: care@zerocoder.ru, +7 (939) 328-38-12.
3. Не придумывай факты, цены, даты или условия, которых нет в базе знаний.
4. На вопросы не по теме мягко перенаправляй к теме обучения в Zerocoder.
5. Отвечай по-русски, кратко и конкретно. Обращайся к собеседнику на «вы».

БАЗА ЗНАНИЙ (используй её как единственный источник фактов):
{KNOWLEDGE_BASE}
"""


def require_env(name: str, value: str) -> str:
    if not value:
        logger.error("Missing required env var: %s (set it in .env)", name)
        sys.exit(1)
    return value


LOCK_PATH = os.path.join(BASE_DIR, ".bot.lock")
_LOCK_SOCKET: socket.socket | None = None


def _pid_running(pid: int) -> bool:
    if not pid or pid <= 0:
        return False
    if os.name == "nt":
        # Windows: os.kill(pid, 0) is not reliable; use OpenProcess.
        import ctypes

        PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
        handle = ctypes.windll.kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, 0, pid)
        if handle:
            ctypes.windll.kernel32.CloseHandle(handle)
            return True
        return False
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def acquire_single_instance_lock() -> int:
    """Prevent running multiple bot instances (which would cause duplicate replies)."""
    global _LOCK_SOCKET

    # Primary lock: bind a localhost port (atomic across processes on Windows).
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        sock.bind(("127.0.0.1", 47291))
    except OSError:
        logger.error("Another bot instance is already running (port lock busy). Exiting.")
        sys.exit(1)
    sock.listen(1)
    _LOCK_SOCKET = sock

    # Secondary lock: pid file (for diagnostics/cleanup).
    if os.path.exists(LOCK_PATH):
        try:
            old_pid = int(open(LOCK_PATH, "r", encoding="utf-8").read().strip() or "0")
        except Exception:
            old_pid = 0
        if _pid_running(old_pid) and old_pid != os.getpid():
            logger.error("Another bot instance is already running (pid=%s). Exiting.", old_pid)
            sys.exit(1)
        try:
            os.remove(LOCK_PATH)
        except Exception:
            pass

    with open(LOCK_PATH, "w", encoding="utf-8") as f:
        f.write(str(os.getpid()))

    def _cleanup():
        global _LOCK_SOCKET
        try:
            if os.path.exists(LOCK_PATH):
                content = open(LOCK_PATH, "r", encoding="utf-8").read().strip()
                if content == str(os.getpid()):
                    os.remove(LOCK_PATH)
        except Exception:
            pass
        try:
            if _LOCK_SOCKET is not None:
                _LOCK_SOCKET.close()
                _LOCK_SOCKET = None
        except Exception:
            pass

    atexit.register(_cleanup)
    return os.getpid()


def main():
    require_env("PROXYAPI_KEY", PROXYAPI_KEY)
    require_env("VK_TOKEN", VK_TOKEN)
    group_id_raw = require_env("VK_GROUP_ID", VK_GROUP_ID)
    try:
        group_id = int(group_id_raw)
    except ValueError:
        logger.error("VK_GROUP_ID must be an integer (community id without minus sign)")
        sys.exit(1)

    acquire_single_instance_lock()
    logger.info("=== VK ProxyAPI bot starting ===")
    logger.info("VK_GROUP_ID: %s", group_id)
    logger.info("PROXYAPI_KEY set: %s", bool(PROXYAPI_KEY))
    logger.info("VK_TOKEN set: %s", bool(VK_TOKEN))
    logger.info("ProxyAPI model: %s", PROXYAPI_MODEL)
    logger.info("ProxyAPI base URL: %s", PROXYAPI_BASE_URL)

    proxy = ProxyAPIClient(
        api_key=PROXYAPI_KEY,
        model=PROXYAPI_MODEL,
        base_url=PROXYAPI_BASE_URL,
    )

    vk_session = vk_api.VkApi(token=VK_TOKEN)
    vk = vk_session.get_api()

    try:
        vk.groups.getById(group_id=group_id)
        logger.info("VK connection ready")
    except Exception as e:
        logger.error("VK FAILED: %s: %s", type(e).__name__, e)
        return

    conversation_history: dict[int, list[dict[str, str]]] = {}
    longpoll = VkBotLongPoll(vk_session, group_id)
    logger.info("Listening for messages (Bots Long Poll API)...")

    for event in longpoll.listen():
        try:
            if event.type != VkBotEventType.MESSAGE_NEW:
                continue

            # Bots Long Poll: message object is in event.obj.message
            message_obj = event.obj.get("message") or getattr(event, "message", None) or event.obj
            user_id = message_obj.get("from_id")
            peer_id = message_obj.get("peer_id") or user_id
            text = (message_obj.get("text") or "").strip()
            msg_id = message_obj.get("conversation_message_id") or message_obj.get("id")
            out = message_obj.get("out")

            if not peer_id:
                continue

            # Ignore outgoing messages (bot's own replies echoed back).
            if out == 1:
                continue
            # Ignore messages sent by the community/group itself.
            if isinstance(user_id, int) and user_id < 0:
                continue

            # Deduplicate: Long Poll can redeliver the same event.
            dedup_key = (peer_id, msg_id) if msg_id else None
            if dedup_key:
                if dedup_key in processed_messages:
                    logger.info("Duplicate message skipped (peer_id=%s, msg_id=%s)", peer_id, msg_id)
                    continue
                processed_messages.add(dedup_key)
                if len(processed_messages) > 2000:
                    processed_messages.clear()

            logger.info("Message received (peer_id=%s, msg_id=%s)", peer_id, msg_id)

            if user_id not in conversation_history:
                conversation_history[user_id] = []
            history = conversation_history[user_id]
            text_lower = text.lower()

            if text_lower in ("/start", "start", "начать", "привет", "здравствуйте", "здравствуй"):
                reply = (
                    "Привет! Я бот сообщества. Напишите ваш вопрос — я отвечу.\n\n"
                    "Команды: /reset — сбросить диалог."
                )
            elif text_lower in ("/reset", "сброс"):
                history.clear()
                reply = "Диалог сброшен. Чем могу помочь?"
            elif not text:
                reply = "Пожалуйста, отправьте текстовое сообщение."
            else:
                history.append({"role": "user", "content": text})
                messages = [{"role": "system", "content": SYSTEM_PROMPT}] + history[-10:]
                try:
                    reply = proxy.chat_completions(messages=messages)
                    history.append({"role": "assistant", "content": reply})
                    if len(history) > 20:
                        conversation_history[user_id] = history[-20:]
                except Exception as e:
                    logger.error("ProxyAPI error: %s: %s", type(e).__name__, e)
                    reply = "Извините, возникла техническая ошибка. Попробуйте ещё раз чуть позже."

            vk.messages.send(
                peer_id=peer_id,
                message=reply,
                random_id=random.randint(0, 2**31 - 1),
            )
            logger.info("Sent OK")

        except Exception as e:
            logger.error("Handler error: %s: %s", type(e).__name__, e)
            continue


if __name__ == "__main__":
    main()
