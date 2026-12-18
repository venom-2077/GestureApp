import sys
import types
import unittest
from unittest.mock import patch
import system_actions

class VoiceFixTests(unittest.TestCase):
    def test_https_endpoint_is_used(self):
        google = types.ModuleType('speech_recognition.recognizers.google')
        calls = []
        def fake_recognize(recognizer, audio, **kwargs):
            calls.append(kwargs)
            return 'volume up'
        google.recognize_legacy = fake_recognize
        sr = types.ModuleType('speech_recognition')
        recogs = types.ModuleType('speech_recognition.recognizers')
        with patch.dict(sys.modules, {
            'speech_recognition':sr,
            'speech_recognition.recognizers':recogs,
            'speech_recognition.recognizers.google':google
        }):
            got = system_actions.transcribe_google_https(object(), object(), 'en-US')
        self.assertEqual(got, 'volume up')
        self.assertEqual(calls[0]['endpoint'], 'https://www.google.com/speech-api/v2/recognize')
        self.assertEqual(calls[0]['language'], 'en-US')

    def test_commands_are_mapped(self):
        self.assertEqual(system_actions.VOICE_ACTIONS['volume up'], 'Volume Up')
        self.assertEqual(system_actions.VOICE_ACTIONS['ارفع الصوت'], 'Volume Up')

if __name__ == '__main__':
    unittest.main()
