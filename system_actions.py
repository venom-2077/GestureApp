"""Explicit, allowlisted Windows/desktop actions used by buttons and gesture mappings."""
from __future__ import annotations
import os
import json
import re
import subprocess
import sys
import threading
from datetime import datetime
from pathlib import Path
from feature_modules import ALLOWED_ACTIONS, app_data_path


def perform_action(name):
    """Run a requested GUI/keyboard action; return a friendly status string."""
    if name not in ALLOWED_ACTIONS and name not in ('Brightness Up','Brightness Down','Minimize Window','Maximize Window','Lock Screen'):
        raise ValueError('Unsupported action')
    if name == 'None': return 'No command assigned'
    import pyautogui as pg
    hotkeys = {
        'Copy': ('ctrl','c'), 'Paste':('ctrl','v'),
        'Select All':('ctrl','a'), 'Undo':('ctrl','z'), 'Redo':('ctrl','y'),
        'Switch Window':('alt','tab'), 'Show Desktop':('win','d'),
        'File Explorer':('win','e'), 'Next Slide':('right',),
        'Previous Slide':('left',), 'Start Slideshow':('f5',),
        'Exit Slideshow':('esc',), 'Zoom In':('ctrl','='), 'Zoom Out':('ctrl','-'),
        'Minimize Window':('win','down'), 'Maximize Window':('win','up')
    }
    media = {'Volume Up':'volumeup','Volume Down':'volumedown','Mute':'volumemute',
             'Media Play/Pause':'playpause', 'Next Track':'nexttrack',
             'Previous Track':'prevtrack'}
    if name in hotkeys:
        combo = hotkeys[name]
        if len(combo) == 1: pg.press(combo[0], _pause=False)
        else: pg.hotkey(*combo, _pause=False)
    elif name in media:
        pg.press(media[name], _pause=False)
    elif name == 'Screenshot':
        folder = app_data_path() / 'Screenshots'
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / ('Screenshot_' + datetime.now().strftime('%Y%m%d_%H%M%S_%f') + '.png')
        pg.screenshot().save(path)
        return 'Saved screenshot: ' + str(path)
    elif name == 'Windows Keyboard':
        if sys.platform != 'win32':
            raise RuntimeError('Windows On-Screen Keyboard is available on Windows only')
        subprocess.Popen(['osk.exe'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    elif name.startswith('Brightness'):
        try:
            import screen_brightness_control as sbc
        except ImportError as err:
            raise RuntimeError('Optional brightness support: pip install screen-brightness-control') from err
        current = sbc.get_brightness(display=0)
        if isinstance(current, list): current = current[0]
        sbc.set_brightness(max(0, min(100, int(current) + (5 if name=='Brightness Up' else -5))), display=0)
    elif name == 'Lock Screen':
        if sys.platform != 'win32':
            raise RuntimeError('Windows-only action')
        import ctypes
        if not ctypes.windll.user32.LockWorkStation():
            raise RuntimeError('Windows refused lock request')
    return name + ' ✓'


VOICE_ACTIONS = {
    'next slide':'Next Slide', 'previous slide':'Previous Slide',
    'volume up':'Volume Up','volume down':'Volume Down','mute':'Mute',
    'play music':'Media Play/Pause', 'pause music':'Media Play/Pause',
    'screenshot':'Screenshot','open keyboard':'Windows Keyboard',
    'copy':'Copy','paste':'Paste','switch window':'Switch Window',
    'الشريحة التالية':'Next Slide','الشريحة السابقة':'Previous Slide',
    'ارفع الصوت':'Volume Up','وطي الصوت':'Volume Down',
    'لقطة شاشة':'Screenshot','نسخ':'Copy','لصق':'Paste',
}


# HTTPS avoids the HTTP -> HTTPS redirect that causes
# "recognition request failed: Temporary Redirect" with urllib POST requests.
# The SpeechRecognition Google *legacy* endpoint is a public/demo service,
# not the authenticated Google Cloud Speech-to-Text API; availability is not guaranteed.
GOOGLE_RECOGNIZER_HTTPS = 'https://www.google.com/speech-api/v2/recognize'


def transcribe_google_https(recognizer, audio, language='en-US'):
    """Transcribe over HTTPS without changing SpeechRecognition's global state.

    SpeechRecognition >= 3.14 exposes recognize_legacy(endpoint=...).
    Never silently fall back to the library's HTTP default.
    """
    try:
        from speech_recognition.recognizers.google import recognize_legacy
    except ImportError as exc:
        raise RuntimeError(
            'Update SpeechRecognition: run FIX_VOICE_DEPENDENCIES.bat, '
            'then reopen GestureFlow.'
        ) from exc
    return recognize_legacy(recognizer, audio, language=language,
                            endpoint=GOOGLE_RECOGNIZER_HTTPS)


class OfflineVoice:
    """Optional local English voice engine, with no network calls."""
    def __init__(self):
        import vosk
        base = Path(sys.executable).parent if getattr(sys, 'frozen', False) else Path(__file__).parent
        candidates = (base / 'models' / 'vosk-en', app_data_path() / 'models' / 'vosk-en')
        model = next((p for p in candidates if (p / 'am').is_dir() and (p / 'conf').is_dir()), None)
        if model is None:
            raise RuntimeError('Offline model missing: place a Vosk English model in models/vosk-en.')
        self.vosk = vosk
        self.model = vosk.Model(str(model))

    def transcribe(self, audio):
        recognizer = self.vosk.KaldiRecognizer(self.model, 16000)
        recognizer.AcceptWaveform(audio.get_raw_data(convert_rate=16000, convert_width=2))
        return json.loads(recognizer.FinalResult()).get('text', '')


def listen_once(callback, language='en-US'):
    """Non-blocking one-shot speech recognition using an HTTPS endpoint.

    Called from a worker thread; callback(action_or_none, report) must queue
    UI updates, not touch Tk directly.
    """
    def work():
        try:
            import speech_recognition as sr
            rec = sr.Recognizer()
            rec.operation_timeout = 12
            with sr.Microphone() as source:
                rec.adjust_for_ambient_noise(source, duration=.4)
                audio = rec.listen(source, timeout=6, phrase_time_limit=4)
            phrase = transcribe_google_https(rec, audio, language).lower().strip()
            matched = next((action for key, action in VOICE_ACTIONS.items() if key in phrase), None)
            callback(matched, 'Heard: ' + phrase + (' -> ' + matched if matched else ' (no mapped command)'))
        except ImportError:
            callback(None, 'Voice libraries missing. Run FIX_VOICE_DEPENDENCIES.bat (internet required).')
        except Exception as e:
            try:
                import speech_recognition as sr
                if isinstance(e, sr.WaitTimeoutError):
                    callback(None, 'No speech detected. Speak closer to your mic and retry VOICE ONCE.')
                elif isinstance(e, sr.UnknownValueError):
                    callback(None, 'Could not understand the command. Speak clearly and try again.')
                elif isinstance(e, sr.RequestError):
                    callback(None, 'Voice network/service error: ' + str(e) +
                             '. Check internet/network; HTTPS endpoint may be unavailable.')
                else:
                    callback(None, 'Voice command failed: ' + str(e))
            except ImportError:
                callback(None, 'Voice command failed: ' + str(e))
    threading.Thread(target=work, daemon=True).start()



def match_voice_action(phrase):
    """Match a complete spoken command, not a substring inside another word.

    Longer commands are considered first (for example, "volume down" before
    the much shorter "down" if such a mapping is added in the future).
    Both English and Arabic mappings from VOICE_ACTIONS remain supported.
    """
    text = str(phrase).casefold().strip()
    for keyword in sorted(VOICE_ACTIONS, key=len, reverse=True):
        if re.search(r'(?<!\w)' + re.escape(keyword.casefold()) + r'(?!\w)', text):
            return VOICE_ACTIONS[keyword]
    return None


class _VoiceCaptureStopped(Exception):
    """Raised inside microphone reads to end an active phrase after OFF."""


class _InterruptibleAudioStream:
    """Allows OFF to interrupt SpeechRecognition's blocking listen loop.

    MicrophoneStream supports read()/close(); delegate every other attribute
    to its original implementation so Microphone.__exit__ still cleans up.
    """

    def __init__(self, stream, stop_event):
        self._stream = stream
        self._stop_event = stop_event

    def read(self, *args, **kwargs):
        if self._stop_event.is_set():
            raise _VoiceCaptureStopped()
        data = self._stream.read(*args, **kwargs)
        if self._stop_event.is_set():
            raise _VoiceCaptureStopped()
        return data

    def __getattr__(self, name):
        return getattr(self._stream, name)


class ContinuousVoiceListener:
    """One microphone worker per active voice session (no Tk calls here).

    Audio is captured in bounded phrases; switching OFF cancels future listens
    and discards any transcription that was already in progress. The microphone
    is closed in the worker's ``with sr.Microphone()`` cleanup. A second worker
    cannot start until the previous one has released its microphone.
    """

    def __init__(self):
        self._lock = threading.Lock()
        self._thread = None
        self._stop_event = None

    def start(self, callback, language='en-US', on_status=None):
        """Start listening; False means an earlier worker is still exiting.

        callback(action, report) and on_status(kind, report) execute on a
        background thread. The caller must dispatch GUI changes to Tk's thread.
        """
        with self._lock:
            if self._thread is not None and self._thread.is_alive():
                return False
            stop_event = threading.Event()
            self._stop_event = stop_event
            self._thread = threading.Thread(
                target=self._run,
                args=(stop_event, callback, language, on_status),
                name='GestureFlow-VoiceListener',
                daemon=True,
            )
            self._thread.start()
            return True

    def stop(self):
        """Disable listening without blocking the Tk GUI thread."""
        with self._lock:
            if self._stop_event is not None:
                self._stop_event.set()

    def is_running(self):
        """True while the microphone worker has not finished cleanup."""
        with self._lock:
            return self._thread is not None and self._thread.is_alive()

    @staticmethod
    def _run(stop_event, callback, language, on_status):
        def report(kind, message):
            if on_status is not None and not stop_event.is_set():
                on_status(kind, message)

        try:
            import speech_recognition as sr
            recognizer = sr.Recognizer()
            recognizer.operation_timeout = 12
            offline = OfflineVoice() if language == 'offline-en' else None
            with sr.Microphone() as source:
                # A stop request interrupts the next audio-buffer read rather
                # than waiting for a complete 4-second spoken phrase.
                if getattr(source, 'stream', None) is not None:
                    source.stream = _InterruptibleAudioStream(source.stream, stop_event)
                # Calibrate just once per ON session, not after each command.
                recognizer.adjust_for_ambient_noise(source, duration=0.35)
                report('listening', 'Voice ON - listening for commands (' + language + ')')

                while not stop_event.is_set():
                    try:
                        # A short wait makes idle OFF respond promptly. A phrase
                        # already being spoken may take up to phrase_time_limit.
                        audio = recognizer.listen(source, timeout=0.8, phrase_time_limit=4)
                    except sr.WaitTimeoutError:
                        continue  # Silence is normal and must not turn OFF voice.

                    if stop_event.is_set():
                        break
                    try:
                        phrase = (offline.transcribe(audio) if offline else
                                  transcribe_google_https(recognizer, audio, language)).casefold().strip()
                    except sr.UnknownValueError:
                        continue  # Noise/unintelligible speech; remain ON.
                    except sr.RequestError as exc:
                        report('warning', 'Voice service/network error: ' + str(exc))
                        stop_event.wait(1.5)
                        continue
                    except Exception as exc:
                        report('warning', 'Voice transcription error: ' + str(exc))
                        stop_event.wait(1.5)
                        continue

                    # OFF always wins, even if a network request just returned.
                    if stop_event.is_set():
                        break
                    if not phrase:
                        continue
                    action = match_voice_action(phrase)
                    if action:
                        callback(action, 'Heard: ' + phrase + ' -> ' + action)
                    else:
                        report('ignored', 'Heard: ' + phrase + ' (no command matched)')
        except _VoiceCaptureStopped:
            pass  # User turned the voice switch OFF during a microphone read.
        except ImportError:
            report('error', 'Voice libraries missing. Run FIX_VOICE_DEPENDENCIES.bat.')
        except Exception as exc:
            report('error', 'Microphone/voice startup failed: ' + str(exc))
