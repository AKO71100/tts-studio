# TTS Studio

![Python](https://img.shields.io/badge/Python-3.10%2B-blue?logo=python&logoColor=white)
![Platform](https://img.shields.io/badge/Platform-Windows-lightgrey?logo=windows)
![License](https://img.shields.io/badge/License-MIT-green)

Desktop приложение для озвучки текста через три независимых провайдера. Тёмная тема, сохранение MP3, управление скоростью и тоном голоса.

![demo](assets/demo.gif)

---

## Провайдеры

| Провайдер | Ключ | Качество | Языков |
|-----------|------|----------|--------|
| **Google TTS** | API key (бесплатно 1 млн символов/мес) | Neural2 / WaveNet | 12+ |
| **Edge TTS** | Не нужен | Microsoft Azure Neural | 40+ |
| **Puter.js** | Не нужен | AWS Polly + ElevenLabs | через браузер |

---

## Возможности

- Сохранение Google API ключа в системный keyring (не хранится в файле)
- Speed и Pitch слайдеры для Edge TTS (SSML `<prosody>`)
- Счётчик символов с подсветкой при превышении лимита
- Сохранение результата в MP3
- Загрузка текста из `.txt` файла
- Сборка в автономный `.exe` без установки Python

---

## Быстрый старт

**Запуск из исходников:**
```bash
pip install edge-tts aiohttp aiofiles keyring
python tts_studio.py
```

**Сборка в EXE (Windows):**
```
Запусти build.bat двойным кликом — Python и зависимости установятся автоматически.
Готовый файл: dist\TTS-Studio.exe
```

---

## Получить Google API ключ (бесплатно)

1. Перейди на [console.cloud.google.com](https://console.cloud.google.com/)
2. APIs & Services → Library → найди **Cloud Text-to-Speech API** → Enable
3. APIs & Services → Credentials → Create Credentials → **API Key**
4. Вставь ключ в приложение и нажми **Сохранить ключ**

---

## Структура проекта

```
tts_studio.py   — основное приложение
build.bat       — сборка в EXE через PyInstaller
tests/
  test_tts_studio.py  — unit-тесты
assets/
  demo.gif      — демонстрация
```

---

## Тесты

```bash
pip install pytest
pytest tests/ -v
```

---

## Лицензия

MIT
