
import os
import requests
from dotenv import load_dotenv

load_dotenv()

API_KEY = os.getenv("OPENROUTER_API_KEY")
MODEL = os.getenv("OPENROUTER_MODEL", "openai/gpt-4o-mini")

API_URL = "https://openrouter.ai/api/v1/chat/completions"


def translate_text(
    text: str,
    source_lang: str = "auto",
    target_lang: str = "English",
    glossary: dict | None = None,
) -> str:
    """Translate text using OpenRouter, optionally applying approved glossary terms."""

    text = text.strip()
    if not text:
        raise ValueError("متن ورودی خالی است.")

    if not API_KEY:
        raise RuntimeError(
            "کلید OpenRouter تنظیم نشده است. مقدار OPENROUTER_API_KEY را در فایل .env بررسی کن."
        )

    glossary = glossary or {}

    glossary_text = "\n".join(
        f"- {term} => {translation}"
        for term, translation in glossary.items()
    )

    if glossary_text:
        glossary_instruction = (
            "Use these approved glossary translations consistently where relevant:\n"
            f"{glossary_text}\n"
        )
    else:
        glossary_instruction = "No approved glossary terms were supplied.\n"

    system_prompt = (
        "You are a professional translator. Translate faithfully and naturally. "
        "Preserve meaning, tone, formatting, and names. "
        "Return only the translated text, without commentary.\n"
        f"{glossary_instruction}"
    )

    user_prompt = (
        f"Source language: {source_lang}\n"
        f"Target language: {target_lang}\n\n"
        "Text to translate:\n"
        f"{text}"
    )

    headers = {
        "Authorization": f"Bearer {API_KEY}",
        "Content-Type": "application/json",
        "HTTP-Referer": "http://localhost",
        "X-Title": "AI Translation Assistant",
    }

    payload = {
        "model": MODEL,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": 0.2,
    }

    try:
        response = requests.post(
            API_URL,
            headers=headers,
            json=payload,
            timeout=60,
        )
        response.raise_for_status()
        data = response.json()
        translation = data["choices"][0]["message"]["content"]

        if not isinstance(translation, str) or not translation.strip():
            raise RuntimeError("سرویس ترجمه نتیجه خالی برگرداند.")

        return translation.strip()

    except requests.Timeout as exc:
        raise RuntimeError("زمان پاسخ OpenRouter تمام شد؛ دوباره تلاش کن.") from exc
    except requests.HTTPError as exc:
        status = exc.response.status_code if exc.response is not None else "unknown"
        if status == 401:
            message = "کلید API نامعتبر است."
        elif status == 402:
            message = "اعتبار یا پرداخت حساب OpenRouter را بررسی کن."
        elif status == 429:
            message = "محدودیت درخواست یا نرخ استفاده از API؛ کمی بعد دوباره تلاش کن."
        else:
            message = f"OpenRouter درخواست را نپذیرفت (HTTP {status})."
        raise RuntimeError(message) from exc
    except (KeyError, IndexError, TypeError, ValueError) as exc:
        raise RuntimeError("پاسخ OpenRouter قابل‌خواندن نیست.") from exc
    except requests.RequestException as exc:
        raise RuntimeError("ارتباط با OpenRouter برقرار نشد؛ اینترنت و اتصال را بررسی کن.") from exc
