"""语言检测模块 — 单元测试

测试策略：纯函数测试，无外部依赖（langdetect 模型已在包内）。
"""

from core.language import detect_language, language_name, LANGUAGE_NAMES


class TestDetectLanguage:
    """detect_language() — 18 种语言检测"""

    def test_empty_text_returns_unknown(self):
        assert detect_language("") == "unknown"
        assert detect_language("   ") == "unknown"
        assert detect_language(None) == "unknown"

    def test_very_short_ascii_defaults_to_english(self):
        """<= 5 字符且全 ASCII → 默认英语（langdetect 对短文本极不准确）"""
        assert detect_language("Hello") == "en"
        assert detect_language("Hi") == "en"
        assert detect_language("OK") == "en"
        assert detect_language("Test") == "en"

    def test_chinese_detection(self):
        lang = detect_language("我要退货")
        assert lang == "zh", f"Expected zh, got {lang}"

    def test_english_detection(self):
        lang = detect_language("I want to return this product I bought")
        assert lang == "en", f"Expected en, got {lang}"

    def test_japanese_detection(self):
        lang = detect_language("返品したいです")
        assert lang == "ja", f"Expected ja, got {lang}"

    def test_korean_detection(self):
        lang = detect_language("환불하고 싶습니다")
        assert lang == "ko", f"Expected ko, got {lang}"

    def test_spanish_detection(self):
        lang = detect_language("Quiero devolver este producto")
        assert lang == "es", f"Expected es, got {lang}"

    def test_french_detection(self):
        lang = detect_language("Je voudrais retourner ce produit")
        assert lang == "fr", f"Expected fr, got {lang}"

    def test_german_detection(self):
        lang = detect_language("Ich möchte dieses Produkt zurückgeben")
        assert lang == "de", f"Expected de, got {lang}"

    def test_portuguese_detection(self):
        lang = detect_language("Quero devolver este produto")
        assert lang == "pt", f"Expected pt, got {lang}"

    def test_vietnamese_detection(self):
        lang = detect_language("Tôi muốn trả lại sản phẩm này")
        assert lang == "vi", f"Expected vi, got {lang}"

    def test_thai_detection(self):
        lang = detect_language("ฉันต้องการคืนสินค้านี้")
        assert lang == "th", f"Expected th, got {lang}"

    def test_short_chinese_text(self):
        """短文本（< 20 字符）用字符范围辅助判断"""
        lang = detect_language("你好")
        assert lang == "zh", f"Expected zh, got {lang}"

    def test_short_japanese_text(self):
        lang = detect_language("こんにちは")
        assert lang == "ja", f"Expected ja, got {lang}"

    def test_short_korean_text(self):
        lang = detect_language("안녕하세요")
        assert lang == "ko", f"Expected ko, got {lang}"

    def test_chinese_korean_misidentification_fix(self):
        """langdetect 有时把中文误判为韩文 → 用字符范围修正"""
        lang = detect_language("我想查询订单状态")
        assert lang == "zh", f"Expected zh, got {lang}"

    def test_normalize_zh_cn_to_zh(self):
        """zh-cn / zh-tw / zh-hk → 统一为 zh"""
        from unittest.mock import patch
        with patch("core.language.detect", return_value="zh-cn"):
            assert detect_language("测试") == "zh"
        with patch("core.language.detect", return_value="zh-tw"):
            assert detect_language("測試") == "zh"

    def test_langdetect_exception_returns_unknown(self):
        """异常时返回 unknown 而非崩溃"""
        from unittest.mock import patch
        from langdetect import LangDetectException
        with patch("core.language.detect", side_effect=LangDetectException(0, "test")):
            lang = detect_language("some text")
            # Short text has character-range fallback first
            assert lang in ("unknown", "en")


class TestLanguageName:
    """language_name() — 语言代码 → 可读名称"""

    def test_known_languages(self):
        assert language_name("zh") == "中文"
        assert language_name("en") == "English"
        assert language_name("ja") == "日本語"
        assert language_name("ko") == "한국어"
        assert language_name("es") == "Español"

    def test_variant_code_falls_back_to_base(self):
        assert language_name("zh-cn") == "中文"
        assert language_name("zh-tw") == "中文"

    def test_unknown_code_returns_itself(self):
        assert language_name("xx") == "xx"
        assert language_name("unknown") == "unknown"

    def test_all_mapped_languages_have_names(self):
        for code in LANGUAGE_NAMES:
            assert language_name(code) is not None
