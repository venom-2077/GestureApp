GestureFlow Voice Fix (Temporary Redirect)

WHAT CHANGED
- system_actions.py now uses HTTPS when requesting Google speech recognition.
- Clearer errors distinguish network issues, unknown speech and missing microphone support.
- FIX_VOICE_DEPENDENCIES.bat installs/updates SpeechRecognition and PyAudio.

HOW TO USE
1. Keep a backup of your existing GestureFlow_Pro_Complete folder.
2. Extract this ZIP into a NEW folder.
3. Double-click FIX_VOICE_DEPENDENCIES.bat (run install.bat first if the .venv environment is absent).
4. Run START.bat, click VOICE: OFF to switch it ON, say: Volume Up. You can issue more commands without clicking again; click VOICE: ON to switch OFF.
5. Under Advanced Settings, set Voice language to en-US for English or ar-EG for Arabic.

LIMITATIONS
The microphone and Google server could not be tested on your Windows PC here.
The public/demo Google endpoint can fail independently of your microphone, and it requires internet.
If redirect persists, retry on a different network; if it still fails, use an authenticated
speech API or offline engine (e.g. Vosk) for competition reliability.

Continuous voice switch: OFF by default. ON listens repeatedly; OFF stops new commands and closes the mic after any current short phrase completes. Voice uses online recognition.
