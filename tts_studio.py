import tkinter as tk
from tkinter import ttk, scrolledtext, messagebox, filedialog
import threading
import base64
import json
import urllib.request
import urllib.error
import os
import sys
import tempfile
import subprocess
import webbrowser
import asyncio
import http.server
import socketserver
import socket

try:
    import keyring
    _KEYRING_OK = True
except ImportError:
    _KEYRING_OK = False

# ─── Puter.js сервер ─────────────────────────────────────────────────────────

_puter_server_instance = None
_puter_html_content = ""


class _PuterHandler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(_puter_html_content.encode("utf-8"))

    def log_message(self, format, *args):
        pass


def _find_free_port():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("", 0))
        return s.getsockname()[1]


def tts_puter_serve(text: str) -> str:
    global _puter_server_instance, _puter_html_content

    safe = text.replace('<', '&lt;').replace('>', '&gt;')
    text_json = json.dumps(text)

    _puter_html_content = f"""<!DOCTYPE html>
<html>
<head>
  <meta charset="UTF-8">
  <title>TTS - Puter.js</title>
  <script src="https://js.puter.com/v2/"></script>
  <style>
    body {{ font-family: Arial, sans-serif; max-width: 700px;
           margin: 40px auto; padding: 20px;
           background: #1e1e1e; color: #d4d4d4; }}
    h2 {{ color: #4ec9b0; }}
    #status {{ margin-top: 20px; font-size: 18px; }}
    #txt {{ background: #252526; padding: 16px; border-radius: 8px;
            line-height: 1.6; margin-top: 12px; white-space: pre-wrap; }}
    button {{ margin-top: 16px; padding: 10px 20px; background: #4ec9b0;
              border: none; color: white; font-size: 14px;
              border-radius: 6px; cursor: pointer; }}
    button:hover {{ background: #3ab09a; }}
  </style>
</head>
<body>
  <h2>TTS Studio — Puter.js</h2>
  <div id="txt">{safe}</div>
  <div id="status">Генерирую озвучку...</div>
  <button onclick="speak()">Повторить</button>
  <script>
  async function speak() {{
    document.getElementById("status").textContent = "Генерирую...";
    try {{
      const audio = await puter.ai.txt2speech({text_json});
      document.getElementById("status").textContent = "Воспроизводится.";
      document.getElementById("status").style.color = "#4ec9b0";
      audio.play();
    }} catch(e) {{
      document.getElementById("status").textContent = "Ошибка: " + e;
      document.getElementById("status").style.color = "#f44747";
    }}
  }}
  speak();
  </script>
</body>
</html>"""

    if _puter_server_instance:
        try:
            _puter_server_instance.shutdown()
        except Exception:
            pass

    port = _find_free_port()
    server = socketserver.TCPServer(("127.0.0.1", port), _PuterHandler)
    server.allow_reuse_address = True
    _puter_server_instance = server
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return f"http://127.0.0.1:{port}"


# ─── audio playback ──────────────────────────────────────────────────────────

def play_audio_bytes(data: bytes, ext="mp3"):
    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=f".{ext}")
    tmp.write(data)
    tmp.close()
    if sys.platform == "win32":
        os.startfile(tmp.name)
    elif sys.platform == "darwin":
        subprocess.Popen(["open", tmp.name])
    else:
        subprocess.Popen(["xdg-open", tmp.name])
    return tmp.name


# ─── Google TTS ───────────────────────────────────────────────────────────────

def tts_google(text: str, voice: str, api_key: str) -> bytes:
    url = f"https://texttospeech.googleapis.com/v1/text:synthesize?key={api_key}"
    payload = json.dumps({
        "input": {"text": text},
        "voice": {"languageCode": voice[:5], "name": voice},
        "audioConfig": {"audioEncoding": "MP3"}
    }).encode()
    req = urllib.request.Request(
        url, data=payload,
        headers={"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        result = json.loads(resp.read())
    return base64.b64decode(result["audioContent"])


# ─── Edge TTS ────────────────────────────────────────────────────────────────

def check_edge_tts():
    try:
        from edge_tts import Communicate  # noqa
        return True
    except Exception:
        return False


def install_edge_tts(callback):
    def _run():
        try:
            subprocess.run(
                [sys.executable, "-m", "pip", "install",
                 "edge-tts", "aiohttp", "aiofiles", "--quiet"],
                check=True,
                capture_output=True
            )
            import importlib.util
            if importlib.util.find_spec("edge_tts") is None:
                callback(False, "Модуль не найден после установки")
                return
            callback(True)
        except Exception as e:
            callback(False, str(e))
    threading.Thread(target=_run, daemon=True).start()


def tts_edge(text: str, voice: str, out_path: str,
             rate: str = "+0%", pitch: str = "+0Hz"):
    from edge_tts import Communicate
    async def _run():
        comm = Communicate(text, voice, rate=rate, pitch=pitch)
        await comm.save(out_path)
    asyncio.run(_run())


def get_edge_voices_async():
    import edge_tts
    async def _run():
        return await edge_tts.list_voices()
    return asyncio.run(_run())


# ─── Voice lists ─────────────────────────────────────────────────────────────

GOOGLE_VOICES = [
    ("ru-RU-Neural2-A", "RU Neural2-A (жен.)"),
    ("ru-RU-Neural2-B", "RU Neural2-B (муж.)"),
    ("ru-RU-Neural2-C", "RU Neural2-C (муж.)"),
    ("ru-RU-Neural2-D", "RU Neural2-D (муж.) ★"),
    ("ru-RU-Neural2-E", "RU Neural2-E (жен.)"),
    ("ru-RU-Wavenet-A",  "RU WaveNet-A (жен.)"),
    ("ru-RU-Wavenet-B",  "RU WaveNet-B (муж.)"),
    ("ru-RU-Wavenet-C",  "RU WaveNet-C (муж.)"),
    ("ru-RU-Wavenet-D",  "RU WaveNet-D (жен.)"),
    ("ru-RU-Wavenet-E",  "RU WaveNet-E (жен.)"),
    ("en-US-Neural2-A",  "EN-US Neural2-A (жен.)"),
    ("en-US-Neural2-D",  "EN-US Neural2-D (муж.)"),
    ("en-US-Neural2-J",  "EN-US Neural2-J (муж.)"),
    ("en-US-Studio-O",   "EN-US Studio-O (жен.) ★"),
    ("en-US-Studio-Q",   "EN-US Studio-Q (муж.) ★"),
    ("en-GB-Neural2-A",  "EN-GB Neural2-A (жен.)"),
    ("en-GB-Neural2-B",  "EN-GB Neural2-B (муж.)"),
    ("en-GB-Neural2-C",  "EN-GB Neural2-C (жен.)"),
    ("en-GB-Neural2-D",  "EN-GB Neural2-D (муж.)"),
    ("uk-UA-Wavenet-A",  "UK WaveNet-A (жен.)"),
    ("uk-UA-Standard-A", "UK Standard-A (жен.)"),
    ("pl-PL-Neural2-A",  "PL Neural2-A (жен.)"),
    ("pl-PL-Neural2-B",  "PL Neural2-B (муж.)"),
    ("de-DE-Neural2-A",  "DE Neural2-A (жен.)"),
    ("de-DE-Neural2-B",  "DE Neural2-B (муж.)"),
    ("de-DE-Neural2-C",  "DE Neural2-C (жен.)"),
    ("de-DE-Neural2-D",  "DE Neural2-D (муж.)"),
    ("fr-FR-Neural2-A",  "FR Neural2-A (жен.)"),
    ("fr-FR-Neural2-B",  "FR Neural2-B (муж.)"),
    ("fr-FR-Neural2-C",  "FR Neural2-C (жен.)"),
    ("fr-FR-Neural2-D",  "FR Neural2-D (муж.)"),
    ("es-ES-Neural2-A",  "ES Neural2-A (жен.)"),
    ("es-ES-Neural2-B",  "ES Neural2-B (муж.)"),
    ("it-IT-Neural2-A",  "IT Neural2-A (жен.)"),
    ("it-IT-Neural2-C",  "IT Neural2-C (муж.)"),
    ("ja-JP-Neural2-B",  "JA Neural2-B (жен.)"),
    ("ja-JP-Neural2-C",  "JA Neural2-C (муж.)"),
    ("ko-KR-Neural2-A",  "KO Neural2-A (жен.)"),
    ("ko-KR-Neural2-B",  "KO Neural2-B (жен.)"),
    ("cmn-CN-Neural2-A", "ZH Neural2-A (жен.)"),
    ("cmn-CN-Neural2-B", "ZH Neural2-B (муж.)"),
    ("ar-XA-Neural2-A",  "AR Neural2-A (жен.)"),
    ("ar-XA-Neural2-B",  "AR Neural2-B (муж.)"),
    ("tr-TR-Neural2-A",  "TR Neural2-A (жен.)"),
    ("hi-IN-Neural2-A",  "HI Neural2-A (жен.)"),
    ("hi-IN-Neural2-B",  "HI Neural2-B (муж.)"),
]

EDGE_VOICES_DEFAULT = [
    ("ru-RU-SvetlanaNeural",     "RU Светлана (жен.) ★"),
    ("ru-RU-DmitryNeural",       "RU Дмитрий (муж.) ★"),
    ("ru-RU-DariyaNeural",       "RU Дария (жен.)"),
    ("en-US-AriaNeural",         "EN-US Aria (жен.)"),
    ("en-US-GuyNeural",          "EN-US Guy (муж.)"),
    ("en-US-JennyNeural",        "EN-US Jenny (жен.)"),
    ("en-US-EricNeural",         "EN-US Eric (муж.)"),
    ("en-US-ChristopherNeural",  "EN-US Christopher (муж.)"),
    ("en-US-RogerNeural",        "EN-US Roger (муж.)"),
    ("en-US-SteffanNeural",      "EN-US Steffan (муж.)"),
    ("en-GB-SoniaNeural",        "EN-GB Sonia (жен.)"),
    ("en-GB-RyanNeural",         "EN-GB Ryan (муж.)"),
    ("en-GB-LibbyNeural",        "EN-GB Libby (жен.)"),
    ("uk-UA-PolinaNeural",       "UK Полина (жен.)"),
    ("uk-UA-OstapNeural",        "UK Остап (муж.)"),
    ("pl-PL-ZofiaNeural",        "PL Zofia (жен.)"),
    ("pl-PL-MarekNeural",        "PL Marek (муж.)"),
    ("de-DE-KatjaNeural",        "DE Katja (жен.)"),
    ("de-DE-ConradNeural",       "DE Conrad (муж.)"),
    ("de-DE-AmalaNeural",        "DE Amala (жен.)"),
    ("de-DE-BerndNeural",        "DE Bernd (муж.)"),
    ("de-DE-ChristophNeural",    "DE Christoph (муж.)"),
    ("de-DE-KillianNeural",      "DE Killian (муж.)"),
    ("de-DE-RalfNeural",         "DE Ralf (муж.)"),
    ("fr-FR-DeniseNeural",       "FR Denise (жен.)"),
    ("fr-FR-HenriNeural",        "FR Henri (муж.)"),
    ("fr-FR-AlainNeural",        "FR Alain (муж.)"),
    ("fr-FR-EloiseNeural",       "FR Eloise (жен.)"),
    ("es-ES-ElviraNeural",       "ES Elvira (жен.)"),
    ("es-ES-AlvaroNeural",       "ES Alvaro (муж.)"),
    ("es-MX-DaliaNeural",        "ES-MX Dalia (жен.)"),
    ("es-MX-JorgeNeural",        "ES-MX Jorge (муж.)"),
    ("it-IT-ElsaNeural",         "IT Elsa (жен.)"),
    ("it-IT-IsabellaNeural",     "IT Isabella (жен.)"),
    ("it-IT-DiegoNeural",        "IT Diego (муж.)"),
    ("pt-BR-FranciscaNeural",    "PT-BR Francisca (жен.)"),
    ("pt-BR-AntonioNeural",      "PT-BR Antonio (муж.)"),
    ("pt-PT-RaquelNeural",       "PT-PT Raquel (жен.)"),
    ("ja-JP-NanamiNeural",       "JA Nanami (жен.)"),
    ("ja-JP-KeitaNeural",        "JA Keita (муж.)"),
    ("ko-KR-SunHiNeural",        "KO SunHi (жен.)"),
    ("ko-KR-InJoonNeural",       "KO InJoon (муж.)"),
    ("zh-CN-XiaoxiaoNeural",     "ZH-CN Xiaoxiao (жен.) ★"),
    ("zh-CN-YunxiNeural",        "ZH-CN Yunxi (муж.)"),
    ("zh-TW-HsiaoChenNeural",    "ZH-TW HsiaoChen (жен.)"),
    ("ar-SA-ZariyahNeural",      "AR-SA Zariyah (жен.)"),
    ("ar-SA-HamedNeural",        "AR-SA Hamed (муж.)"),
    ("ar-EG-SalmaNeural",        "AR-EG Salma (жен.)"),
    ("tr-TR-EmelNeural",         "TR Emel (жен.)"),
    ("tr-TR-AhmetNeural",        "TR Ahmet (муж.)"),
    ("hi-IN-SwaraNeural",        "HI Swara (жен.)"),
    ("hi-IN-MadhurNeural",       "HI Madhur (муж.)"),
    ("nl-NL-FennaNeural",        "NL Fenna (жен.)"),
    ("nl-NL-MaartenNeural",      "NL Maarten (муж.)"),
    ("sv-SE-SofieNeural",        "SV Sofie (жен.)"),
    ("sv-SE-MattiasNeural",      "SV Mattias (муж.)"),
    ("nb-NO-PernilleNeural",     "NO Pernille (жен.)"),
    ("nb-NO-FinnNeural",         "NO Finn (муж.)"),
    ("da-DK-ChristelNeural",     "DA Christel (жен.)"),
    ("da-DK-JeppeNeural",        "DA Jeppe (муж.)"),
    ("fi-FI-NooraNeural",        "FI Noora (жен.)"),
    ("fi-FI-HarriNeural",        "FI Harri (муж.)"),
    ("cs-CZ-VlastaNeural",       "CS Vlasta (жен.)"),
    ("cs-CZ-AntoninNeural",      "CS Antonin (муж.)"),
    ("ro-RO-AlinaNeural",        "RO Alina (жен.)"),
    ("ro-RO-EmilNeural",         "RO Emil (муж.)"),
    ("hu-HU-NoemiNeural",        "HU Noemi (жен.)"),
    ("hu-HU-TamasNeural",        "HU Tamas (муж.)"),
    ("el-GR-AthinaNeural",       "EL Athina (жен.)"),
    ("el-GR-NestorasNeural",     "EL Nestor (муж.)"),
    ("he-IL-HilaNeural",         "HE Hila (жен.)"),
    ("he-IL-AvriNeural",         "HE Avri (муж.)"),
    ("th-TH-PremwadeeNeural",    "TH Premwadee (жен.)"),
    ("th-TH-NiwatNeural",        "TH Niwat (муж.)"),
    ("vi-VN-HoaiMyNeural",       "VI HoaiMy (жен.)"),
    ("vi-VN-NamMinhNeural",      "VI NamMinh (муж.)"),
    ("id-ID-GadisNeural",        "ID Gadis (жен.)"),
    ("id-ID-ArdiNeural",         "ID Ardi (муж.)"),
]


# ─── colors / fonts ──────────────────────────────────────────────────────────

BG       = "#1e1e1e"
BG2      = "#252526"
FG       = "#d4d4d4"
ACC      = "#4ec9b0"
BLUE     = "#007acc"
BTN_DARK = "#3c3c3c"
BTN_NAVY = "#1a3a5c"
FONT     = ("Segoe UI", 10)
FONT_SM  = ("Segoe UI", 9)
FONT_BIG = ("Segoe UI", 11)
MONO     = ("Consolas", 10)


# ─── App ─────────────────────────────────────────────────────────────────────

class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("TTS Studio")
        self.geometry("780x680")
        self.resizable(True, True)
        self.configure(bg=BG)
        self._last_google = None
        self._last_edge   = None
        self._edge_voices = list(EDGE_VOICES_DEFAULT)
        self._build_style()
        self._build_ui()
        # Загрузить сохранённый ключ из keyring при старте
        if _KEYRING_OK:
            _saved = keyring.get_password("tts-studio", "google_api_key")
            if _saved:
                self.g_key.insert(0, _saved)
        if check_edge_tts():
            threading.Thread(
                target=self._load_edge_voices, daemon=True
            ).start()

    def _build_style(self):
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure("TNotebook",
                        background=BG, borderwidth=0)
        style.configure("TNotebook.Tab",
                        background=BTN_DARK, foreground=FG,
                        padding=[12, 6], font=FONT_SM)
        style.map("TNotebook.Tab",
                  background=[("selected", BG2)],
                  foreground=[("selected", ACC)])
        style.configure("TCombobox",
                        fieldbackground=BG2, background=BG2,
                        foreground=FG, selectbackground=BG2,
                        selectforeground=FG, borderwidth=0,
                        arrowcolor=FG)
        style.map("TCombobox",
                  fieldbackground=[("readonly", BG2)],
                  selectbackground=[("readonly", BG2)],
                  foreground=[("readonly", FG)])
        self.option_add("*TCombobox*Listbox.background", BG2)
        self.option_add("*TCombobox*Listbox.foreground", FG)
        self.option_add("*TCombobox*Listbox.selectBackground", BLUE)
        self.option_add("*TCombobox*Listbox.font", FONT_SM)

    def _build_ui(self):
        # status bar
        self.status_var = tk.StringVar(value="Готов.")
        tk.Label(self, textvariable=self.status_var,
                 bg="#007acc", fg="white",
                 font=FONT_SM, anchor="w", padx=10
                 ).pack(side="bottom", fill="x")

        nb = ttk.Notebook(self)
        nb.pack(fill="both", expand=True, padx=6, pady=6)

        self._tab_google(nb)
        self._tab_edge(nb)
        self._tab_puter(nb)

    # ── Google tab ───────────────────────────────────────────────────────────

    def _tab_google(self, nb):
        f = tk.Frame(nb, bg=BG)
        nb.add(f, text="  Google TTS  ")

        tk.Label(f, text="Google API ключ:",
                 bg=BG, fg=FG, font=FONT_SM
                 ).pack(anchor="w", padx=14, pady=(14, 2))
        self.g_key = tk.Entry(
            f, bg=BG2, fg=FG, insertbackground=FG,
            relief="flat", font=MONO, show="*"
        )
        self.g_key.pack(fill="x", padx=14, ipady=7)

        _krow = tk.Frame(f, bg=BG)
        _krow.pack(fill="x", padx=14, pady=(4, 0))
        self._btn(_krow, "Сохранить ключ", BTN_DARK,
                  self._save_api_key).pack(side="left")
        self.key_status = tk.Label(_krow, text="", bg=BG,
                                   fg="#6a9955", font=FONT_SM)
        self.key_status.pack(side="left", padx=8)

        row = tk.Frame(f, bg=BG)
        row.pack(fill="x", padx=14, pady=(10, 4))
        tk.Label(row, text="Голос:", bg=BG, fg=FG,
                 font=FONT_SM).pack(side="left", padx=(0, 8))
        self.g_voice = ttk.Combobox(
            row, values=[v[1] for v in GOOGLE_VOICES],
            state="readonly", width=38
        )
        self.g_voice.current(3)
        self.g_voice.pack(side="left")

        tk.Label(f, text="Текст для озвучки:",
                 bg=BG, fg=FG, font=FONT_SM
                 ).pack(anchor="w", padx=14, pady=(8, 2))
        self.g_text = scrolledtext.ScrolledText(
            f, bg=BG2, fg=FG, insertbackground=FG,
            relief="flat", font=FONT_BIG, height=9, wrap="word"
        )
        self.g_text.pack(fill="both", expand=True, padx=14)
        self.g_char_label = tk.Label(
            f, text="Символов: 0 / 1 000 000",
            bg=BG, fg="#555555", font=("Segoe UI", 8), anchor="e"
        )
        self.g_char_label.pack(fill="x", padx=14)
        self.g_text.bind("<KeyRelease>", self._update_char_count)

        brow = tk.Frame(f, bg=BG)
        brow.pack(fill="x", padx=14, pady=10)
        self._btn(brow, "Озвучить", ACC,
                  self._google_run).pack(side="left", padx=(0, 5))
        self._btn(brow, "Сохранить MP3", BTN_DARK,
                  self._save_google).pack(side="left", padx=(0, 5))
        self._btn(brow, "Открыть файл", BTN_NAVY,
                  lambda: self._open_file(self.g_text)).pack(side="left", padx=(0, 5))
        self._btn(brow, "Вставить текст", BTN_NAVY,
                  lambda: self._paste_text(self.g_text)).pack(side="left")

        tk.Label(f,
                 text="Бесплатно: 1 млн символов/месяц  |  console.cloud.google.com",
                 bg=BG, fg="#555555", font=("Segoe UI", 8)
                 ).pack(anchor="w", padx=14, pady=(0, 4))

    # ── Edge tab ─────────────────────────────────────────────────────────────

    def _tab_edge(self, nb):
        f = tk.Frame(nb, bg=BG)
        nb.add(f, text="  Edge TTS (без ключа)  ")

        self.edge_banner = tk.Frame(f, bg="#1a3a1a")
        self.edge_banner.pack(fill="x", padx=14, pady=(12, 0))
        tk.Label(self.edge_banner,
                 text="edge-tts не установлен. Нажми для установки (нужен интернет).",
                 bg="#1a3a1a", fg="#a8d8a8", font=FONT_SM
                 ).pack(side="left", padx=10, pady=8)
        self._btn(self.edge_banner, "Установить", ACC,
                  self._install_edge).pack(side="right", padx=10, pady=6)

        if check_edge_tts():
            self.edge_banner.pack_forget()

        tk.Label(f,
                 text="Microsoft Azure Neural — бесплатно, без ключа, прямо в приложении.",
                 bg=BG, fg=FG, font=FONT_SM
                 ).pack(anchor="w", padx=14, pady=(10, 2))

        row = tk.Frame(f, bg=BG)
        row.pack(fill="x", padx=14, pady=(4, 4))
        tk.Label(row, text="Голос:", bg=BG, fg=FG,
                 font=FONT_SM).pack(side="left", padx=(0, 8))
        self.e_voice = ttk.Combobox(
            row, values=[v[1] for v in self._edge_voices],
            state="readonly", width=40
        )
        self.e_voice.current(0)
        self.e_voice.pack(side="left")
        self._btn(row, "Обновить список", BTN_DARK,
                  self._refresh_edge_voices).pack(side="left", padx=(8, 0))

        # ── Speed / Pitch ─────────────────────────────────────────────────
        sp_row = tk.Frame(f, bg=BG)
        sp_row.pack(fill="x", padx=14, pady=(4, 0))
        tk.Label(sp_row, text="Speed:", bg=BG, fg=FG,
                 font=FONT_SM, width=6).pack(side="left")
        self.e_speed = tk.Scale(
            sp_row, from_=-50, to=50, orient="horizontal",
            bg=BG, fg=FG, highlightthickness=0,
            troughcolor=BG2, activebackground=ACC,
            length=160, resolution=5, tickinterval=25,
            font=("Segoe UI", 7)
        )
        self.e_speed.set(0)
        self.e_speed.pack(side="left", padx=(0, 16))
        tk.Label(sp_row, text="Pitch:", bg=BG, fg=FG,
                 font=FONT_SM, width=5).pack(side="left")
        self.e_pitch = tk.Scale(
            sp_row, from_=-20, to=20, orient="horizontal",
            bg=BG, fg=FG, highlightthickness=0,
            troughcolor=BG2, activebackground=ACC,
            length=160, resolution=2, tickinterval=10,
            font=("Segoe UI", 7)
        )
        self.e_pitch.set(0)
        self.e_pitch.pack(side="left")
        tk.Label(sp_row,
                 text="Speed −50%…+50%  |  Pitch −20Hz…+20Hz",
                 bg=BG, fg="#555555", font=("Segoe UI", 7)
                 ).pack(side="left", padx=10)

        tk.Label(f, text="Текст для озвучки:",
                 bg=BG, fg=FG, font=FONT_SM
                 ).pack(anchor="w", padx=14, pady=(6, 2))
        self.e_text = scrolledtext.ScrolledText(
            f, bg=BG2, fg=FG, insertbackground=FG,
            relief="flat", font=FONT_BIG, height=9, wrap="word"
        )
        self.e_text.pack(fill="both", expand=True, padx=14)
        self.e_char_label = tk.Label(
            f, text="Символов: 0",
            bg=BG, fg="#555555", font=("Segoe UI", 8), anchor="e"
        )
        self.e_char_label.pack(fill="x", padx=14)
        self.e_text.bind("<KeyRelease>", self._update_edge_char_count)

        brow = tk.Frame(f, bg=BG)
        brow.pack(fill="x", padx=14, pady=10)
        self._btn(brow, "Озвучить", ACC,
                  self._edge_run).pack(side="left", padx=(0, 5))
        self._btn(brow, "Сохранить MP3", BTN_DARK,
                  self._save_edge).pack(side="left", padx=(0, 5))
        self._btn(brow, "Открыть файл", BTN_NAVY,
                  lambda: self._open_file(self.e_text)).pack(side="left", padx=(0, 5))
        self._btn(brow, "Вставить текст", BTN_NAVY,
                  lambda: self._paste_text(self.e_text)).pack(side="left")

    # ── Puter tab ────────────────────────────────────────────────────────────

    def _tab_puter(self, nb):
        f = tk.Frame(nb, bg=BG)
        nb.add(f, text="  Puter.js (браузер)  ")

        info = (
            "Puter.js — бесплатно, без регистрации, без ключей.\n"
            "Под капотом AWS Polly + ElevenLabs.\n\n"
            "Нажми «Открыть в браузере» — страница откроется и сразу озвучит текст."
        )
        tk.Label(f, text=info, bg=BG, fg=FG, font=FONT,
                 justify="left").pack(anchor="w", padx=14, pady=(16, 8))

        tk.Label(f, text="Текст для озвучки:",
                 bg=BG, fg=FG, font=FONT_SM
                 ).pack(anchor="w", padx=14)
        self.p_text = scrolledtext.ScrolledText(
            f, bg=BG2, fg=FG, insertbackground=FG,
            relief="flat", font=FONT_BIG, height=12, wrap="word"
        )
        self.p_text.pack(fill="both", expand=True, padx=14)

        brow = tk.Frame(f, bg=BG)
        brow.pack(fill="x", padx=14, pady=10)
        self._btn(brow, "Открыть в браузере", ACC,
                  self._puter_run).pack(side="left", padx=(0, 5))
        self._btn(brow, "Открыть файл", BTN_NAVY,
                  lambda: self._open_file(self.p_text)).pack(side="left", padx=(0, 5))
        self._btn(brow, "Вставить текст", BTN_NAVY,
                  lambda: self._paste_text(self.p_text)).pack(side="left")

    # ── helpers ──────────────────────────────────────────────────────────────

    def _btn(self, parent, text, bg, cmd):
        b = tk.Button(
            parent, text=text, command=cmd,
            bg=bg, fg="white",
            activebackground=bg, activeforeground="white",
            relief="flat", font=("Segoe UI", 9, "bold"),
            padx=12, pady=7, cursor="hand2", bd=0
        )
        lighter = self._lighten(bg)
        b.bind("<Enter>", lambda e: b.config(bg=lighter))
        b.bind("<Leave>", lambda e: b.config(bg=bg))
        return b

    @staticmethod
    def _lighten(h: str) -> str:
        h = h.lstrip("#")
        r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
        return f"#{min(255,r+30):02x}{min(255,g+30):02x}{min(255,b+30):02x}"

    def _set_status(self, msg: str):
        self.status_var.set(msg)
        self.update_idletasks()

    def _open_file(self, widget):
        path = filedialog.askopenfilename(
            title="Открыть текстовый файл",
            filetypes=[("Текстовые файлы", "*.txt"), ("Все файлы", "*.*")]
        )
        if not path:
            return
        try:
            with open(path, "r", encoding="utf-8", errors="replace") as fh:
                content = fh.read()
            widget.delete("1.0", "end")
            widget.insert("1.0", content)
            self._set_status(f"Файл загружен: {os.path.basename(path)}")
        except Exception as e:
            messagebox.showerror("Ошибка", f"Не удалось открыть файл:\n{e}")

    def _paste_text(self, widget):
        try:
            text = self.clipboard_get()
            if text:
                widget.delete("1.0", "end")
                widget.insert("1.0", text)
                self._set_status("Текст вставлен из буфера обмена.")
        except tk.TclError:
            messagebox.showinfo("Буфер пуст",
                "Буфер обмена пуст или содержит не текст.")

    # ── Google ───────────────────────────────────────────────────────────────

    def _google_run(self):
        key   = self.g_key.get().strip()
        text  = self.g_text.get("1.0", "end").strip()
        idx   = self.g_voice.current()
        voice = GOOGLE_VOICES[idx][0] if idx >= 0 else "ru-RU-Neural2-D"
        if not key:
            messagebox.showwarning("API ключ", "Введи Google API ключ.")
            return
        if not text:
            messagebox.showwarning("Текст", "Введи текст.")
            return

        def _run():
            try:
                self._set_status("Отправляю запрос в Google TTS...")
                data = tts_google(text, voice, key)
                self._last_google = data
                play_audio_bytes(data)
                self._set_status(
                    f"Готово! {len(data)//1024} КБ — открыто в плеере."
                )
            except urllib.error.HTTPError as e:
                body = e.read().decode(errors="replace")
                self._set_status(f"Ошибка HTTP {e.code}")
                messagebox.showerror("Ошибка Google TTS",
                                     f"HTTP {e.code}\n\n{body[:500]}")
            except Exception as ex:
                self._set_status(f"Ошибка: {ex}")
                messagebox.showerror("Ошибка", str(ex))

        threading.Thread(target=_run, daemon=True).start()

    def _save_google(self):
        if not self._last_google:
            messagebox.showinfo("Нет аудио",
                "Сначала сгенерируй озвучку через Google TTS.")
            return
        path = filedialog.asksaveasfilename(
            defaultextension=".mp3",
            filetypes=[("MP3", "*.mp3"), ("Все файлы", "*.*")],
            title="Сохранить MP3"
        )
        if path:
            with open(path, "wb") as fh:
                fh.write(self._last_google)
            self._set_status(f"Сохранено: {path}")

    # ── Edge ─────────────────────────────────────────────────────────────────

    def _install_edge(self):
        self._set_status("Устанавливаю edge-tts...")

        def _cb(ok, err=None):
            if ok:
                self.after(0, self.edge_banner.pack_forget)
                threading.Thread(
                    target=self._load_edge_voices, daemon=True
                ).start()
                self._set_status("edge-tts установлен.")
            else:
                self._set_status("Ошибка установки")
                messagebox.showerror("Ошибка",
                    f"Не удалось установить edge-tts:\n{err}")

        install_edge_tts(_cb)

    def _load_edge_voices(self):
        try:
            raw = get_edge_voices_async()
            voices = []
            for v in sorted(raw, key=lambda x: x["ShortName"]):
                name   = v["ShortName"]
                locale = v.get("Locale", "")
                gender = "жен." if v.get("Gender") == "Female" else "муж."
                friendly = (v.get("FriendlyName", name)
                            .replace("Microsoft ", "")
                            .replace(" Online (Natural) - ", " - "))
                voices.append((name, f"{locale} {friendly} ({gender})"))
            self._edge_voices = voices
            self.after(0, self._update_edge_combo)
        except Exception:
            pass

    def _update_edge_combo(self):
        self.e_voice["values"] = [v[1] for v in self._edge_voices]
        self.e_voice.current(0)

    def _refresh_edge_voices(self):
        if not check_edge_tts():
            messagebox.showwarning("edge-tts",
                "Сначала установи edge-tts.")
            return
        self._set_status("Загружаю список голосов...")
        threading.Thread(
            target=self._load_edge_voices, daemon=True
        ).start()

    def _edge_run(self):
        if not check_edge_tts():
            messagebox.showwarning("edge-tts не установлен",
                "Нажми кнопку 'Установить' вверху вкладки.")
            return
        text = self.e_text.get("1.0", "end").strip()
        idx  = self.e_voice.current()
        if not text:
            messagebox.showwarning("Текст", "Введи текст.")
            return
        voice = self._edge_voices[idx][0] if idx >= 0 else "ru-RU-SvetlanaNeural"

        def _run():
            try:
                self._set_status(f"Генерирую через Edge TTS ({voice})...")
                tmp = tempfile.NamedTemporaryFile(
                    delete=False, suffix=".mp3"
                )
                tmp.close()
                rate_str  = f"{int(self.e_speed.get()):+d}%"
                pitch_str = f"{int(self.e_pitch.get()):+d}Hz"
                tts_edge(text, voice, tmp.name, rate=rate_str, pitch=pitch_str)
                with open(tmp.name, "rb") as fh:
                    self._last_edge = fh.read()
                play_audio_bytes(self._last_edge)
                size = os.path.getsize(tmp.name)
                self._set_status(
                    f"Готово! {size//1024} КБ — открыто в плеере."
                )
            except Exception as ex:
                self._set_status(f"Ошибка Edge TTS: {ex}")
                messagebox.showerror("Ошибка Edge TTS", str(ex))

        threading.Thread(target=_run, daemon=True).start()

    def _save_edge(self):
        if not self._last_edge:
            messagebox.showinfo("Нет аудио",
                "Сначала сгенерируй озвучку через Edge TTS.")
            return
        path = filedialog.asksaveasfilename(
            defaultextension=".mp3",
            filetypes=[("MP3", "*.mp3"), ("Все файлы", "*.*")],
            title="Сохранить MP3"
        )
        if path:
            with open(path, "wb") as fh:
                fh.write(self._last_edge)
            self._set_status(f"Сохранено: {path}")

    # ── Puter ────────────────────────────────────────────────────────────────

    def _puter_run(self):
        text = self.p_text.get("1.0", "end").strip()
        if not text:
            messagebox.showwarning("Текст", "Введи текст.")
            return
        url = tts_puter_serve(text)
        webbrowser.open(url)
        self._set_status(f"Браузер открыт: {url}")

    # ── Security & UX helpers ─────────────────────────────────────────────────

    def _save_api_key(self):
        key = self.g_key.get().strip()
        if not key:
            messagebox.showwarning("Ключ пуст", "Сначала введи API ключ.")
            return
        if _KEYRING_OK:
            keyring.set_password("tts-studio", "google_api_key", key)
            self.key_status.config(text="✓ Ключ сохранён в keyring", fg="#6a9955")
            self.after(3000, lambda: self.key_status.config(text=""))
        else:
            messagebox.showwarning(
                "keyring не установлен",
                "Установи: pip install keyring\n\nКлюч не будет сохранён."
            )

    def _update_char_count(self, event=None):
        count = len(self.g_text.get("1.0", "end-1c"))
        limit = 1_000_000
        color = "#e05252" if count > limit else "#555555"
        self.g_char_label.config(
            text=f"Символов: {count:,} / {limit:,}".replace(",", "\u00a0"),
            fg=color
        )

    def _update_edge_char_count(self, event=None):
        count = len(self.e_text.get("1.0", "end-1c"))
        self.e_char_label.config(
            text=f"Символов: {count:,}".replace(",", "\u00a0")
        )


if __name__ == "__main__":
    app = App()
    app.mainloop()