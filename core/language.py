"""语言检测 — 判断买家输入的语言"""

from __future__ import annotations

from typing import Final

from langdetect import detect, DetectorFactory, LangDetectException

# 保证结果可复现
DetectorFactory.seed = 42

# ISO 代码 -> 可读名称
LANGUAGE_NAMES: Final[dict[str, str]] = {
    "zh": "中文",
    "en": "English",
    "es": "Español",
    "ja": "日本語",
    "ko": "한국어",
    "fr": "Français",
    "de": "Deutsch",
    "pt": "Português",
    "ar": "العربية",
    "ru": "Русский",
    "vi": "Tiếng Việt",
    "th": "ภาษาไทย",
    "it": "Italiano",
    "nl": "Nederlands",
    "tr": "Türkçe",
    "id": "Bahasa Indonesia",
    "ms": "Bahasa Melayu",
    "hi": "हिन्दी",
}

# 常见韩语特有字符范围
_KOREAN_RANGE: Final[set[int]] = set(range(ord("가"), ord("힣") + 1))
# 常见日语特有字符范围（平假名、片假名）
_JAPANESE_HIRAGANA: Final[set[int]] = set(range(ord("ぁ"), ord("ゟ") + 1))
_JAPANESE_KATAKANA: Final[set[int]] = set(range(ord("ァ"), ord("ヿ") + 1))


def _has_korean(text: str) -> bool:
    """粗略检测是否包含韩文"""
    return any(ord(c) in _KOREAN_RANGE for c in text)


def _has_chinese(text: str) -> bool:
    """粗略检测是否包含汉字（CJK 统一表意文字）"""
    return any("一" <= c <= "鿿" or "㐀" <= c <= "䶿" for c in text)


def _has_japanese(text: str) -> bool:
    """粗略检测是否包含假名"""
    return any(
        ord(c) in _JAPANESE_HIRAGANA or ord(c) in _JAPANESE_KATAKANA
        for c in text
    )


def detect_language(text: str) -> str:
    """检测文本语言，返回 ISO 639-1 代码

    Args:
        text: 用户输入的文本

    Returns:
        语言代码（如 "zh", "en", "es"），检测失败返回 "unknown"
    """
    if not text or not text.strip():
        return "unknown"

    text = text.strip()

    # 短文本（<= 5 字符）且为纯 ASCII -> 默认英语
    # langdetect 对短文本极不准确（如 "Hello" → fi）
    if len(text) <= 5 and all(ord(c) < 128 for c in text):
        return "en"

    # 先做字符范围检测（langdetect 对短文本可能不准确）
    try:
        lang = detect(text)
    except LangDetectException:
        lang = "unknown"

    # 对短文本（< 20 字符），用字符范围辅助判断
    if len(text) < 20:
        if _has_korean(text):
            return "ko"
        if _has_japanese(text):
            return "ja"
        if _has_chinese(text):
            return "zh"

    # langdetect 有时会把中文误判为 ko/ja，用字符范围修正
    if lang in ("ko", "ja") and _has_chinese(text) and not _has_korean(text) and not _has_japanese(text):
        return "zh"

    # 标准化语言代码：zh-cn/zh-tw/zh-hk → zh
    base = lang.split("-")[0]
    return base


def language_name(code: str) -> str:
    """返回语言代码的可读名称"""
    # 处理 "zh-cn" -> "zh" 这类变体
    base = code.split("-")[0] if "-" in code else code
    name = LANGUAGE_NAMES.get(code)
    if name:
        return name
    return LANGUAGE_NAMES.get(base, code)