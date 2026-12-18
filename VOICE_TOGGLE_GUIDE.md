# GestureFlow Pro — Continuous Voice Commands

## What changed

The Windows desktop app's **VOICE ONCE** button has been replaced by a **VOICE: OFF / VOICE: ON** toggle.

1. Start the app with `START.bat`. Voice is **OFF** by default.
2. Click **VOICE: OFF**. The button changes to **VOICE: ON**, and the status line below the buttons indicates when the microphone is listening.
3. Say **"volume up"**, **"next slide"**, **"screenshot"**, or another mapped command. After the action, you can say another command without clicking again. The camera does not need to be running.
4. Click **VOICE: ON** to turn it **OFF**. New recordings stop, late command results are discarded, and the microphone closes. Audio capture is interruptible, but an already-running online transcription can delay microphone resource release until the request finishes.
5. Closing the application also stops voice listening.

Use **Advanced Settings > Voice recognition language** to select `en-US` or `ar-EG` before switching voice ON. Switching the language while voice is already ON requires an OFF/ON cycle to take effect.

## Requirements

This feature uses `SpeechRecognition`, `PyAudio`, your microphone, Internet access, and the SpeechRecognition Google legacy demo HTTPS endpoint. Install dependencies with `install.bat`, followed by `FIX_VOICE_DEPENDENCIES.bat` if needed. That endpoint is not a guaranteed production service.

**Privacy:** While ON, recognized speech clips are submitted to Google's recognition service for transcription and compared to the command list. It is not an offline wake-word engine and does not restrict recording to only the command words. Use OFF when you do not want the microphone in use. Voice does not turn on automatically at launch.

## Tests

On an installed Windows environment, run `RUN_TESTS.bat`. A new `test_voice_toggle.py` checks repeated commands, full command matching, microphone cleanup, OFF during an in-flight transcription, and interruption of recording.

The `web/` folder is a separate demo; these changes are for the Python Windows desktop app.
