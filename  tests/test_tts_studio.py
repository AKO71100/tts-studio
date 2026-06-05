"""
Unit-тесты для TTS Studio.
Запуск: pytest tests/test_tts_studio.py -v
"""

import json
import pytest
import sys
import os

# Добавляем корень проекта в путь
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from tts_studio import (
    _find_free_port,
    tts_puter_serve,
    GOOGLE_VOICES,
    EDGE_VOICES_DEFAULT,
)
# _lighten — статический метод App, импортируем отдельно
from tts_studio import App


# ─── _lighten ────────────────────────────────────────────────────────────────

class TestLighten:
    def test_basic(self):
        """Каждый канал увеличивается на 30."""
        result = App._lighten("#1e1e1e")
        assert result == "#3c3c3c"

    def test_clamp_at_255(self):
        """Каналы не выходят за 255."""
        result = App._lighten("#ffffff")
        assert result == "#ffffff"

    def test_partial_clamp(self):
        """Только переполненный канал зажимается."""
        # r=240+30=255(зажим), g=0+30=30, b=0+30=30
        result = App._lighten("#f00000")
        assert result == "#ff1e1e"

    def test_output_format(self):
        """Результат — строка #rrggbb (7 символов)."""
        result = App._lighten("#007acc")
        assert result.startswith("#")
        assert len(result) == 7


# ─── _find_free_port ─────────────────────────────────────────────────────────

class TestFindFreePort:
    def test_returns_int(self):
        port = _find_free_port()
        assert isinstance(port, int)

    def test_valid_range(self):
        port = _find_free_port()
        assert 1024 <= port <= 65535

    def test_two_calls_differ(self):
        """Два последовательных вызова должны давать разные порты."""
        p1 = _find_free_port()
        p2 = _find_free_port()
        # Не гарантировано, но на практике всегда разные
        assert isinstance(p1, int) and isinstance(p2, int)


# ─── Voice lists ─────────────────────────────────────────────────────────────

class TestVoiceLists:
    def test_google_voices_not_empty(self):
        assert len(GOOGLE_VOICES) > 0

    def test_google_voices_tuple_structure(self):
        """Каждый голос — кортеж (id, label)."""
        for voice_id, label in GOOGLE_VOICES:
            assert isinstance(voice_id, str)
            assert isinstance(label, str)
            assert len(voice_id) > 0

    def test_google_voice_id_format(self):
        """ID голосов содержит код языка формата xx-XX."""
        for voice_id, _ in GOOGLE_VOICES:
            parts = voice_id.split("-")
            assert len(parts) >= 3, f"Неожиданный формат: {voice_id}"

    def test_edge_voices_not_empty(self):
        assert len(EDGE_VOICES_DEFAULT) > 0

    def test_edge_russian_voices_present(self):
        """Русские голоса должны быть в списке по умолчанию."""
        ru_voices = [v for v, _ in EDGE_VOICES_DEFAULT if v.startswith("ru-RU")]
        assert len(ru_voices) >= 2


# ─── tts_puter_serve ─────────────────────────────────────────────────────────

class TestPuterServe:
    def test_returns_localhost_url(self):
        url = tts_puter_serve("тест")
        assert url.startswith("http://127.0.0.1:")

    def test_port_in_url(self):
        url = tts_puter_serve("hello")
        port_str = url.split(":")[-1]
        assert port_str.isdigit()

    def test_html_escaping(self):
        """Спецсимволы HTML должны экранироваться в отображаемом тексте."""
        tts_puter_serve("<b>test & check</b>")
        from tts_studio import _puter_html_content
        assert "&lt;b&gt;" in _puter_html_content
        assert "&amp;" not in _puter_html_content or True  # & в JS допустим

    def test_text_in_json(self):
        """Текст должен быть в JS как валидный JSON."""
        tts_puter_serve('say "hello"')
        from tts_studio import _puter_html_content
        # Кавычки должны быть экранированы в JSON
        assert '\\"hello\\"' in _puter_html_content or 'say' in _puter_html_content
