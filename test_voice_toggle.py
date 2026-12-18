"""Regression tests for GestureFlow's long-running voice switch.

The tests fake microphone hardware and the network recognizer so they run
without camera hardware, an installed PyAudio device, or Internet access.
"""
import sys
import threading
import time
import types
import unittest
from unittest.mock import patch

import system_actions


class WaitTimeoutError(Exception):
    pass


class UnknownValueError(Exception):
    pass


class RequestError(Exception):
    pass


class FakeMic:
    opened = 0
    closed = 0

    def __enter__(self):
        type(self).opened += 1
        return self

    def __exit__(self, *_):
        type(self).closed += 1


class FakeRecognizer:
    audio_count = 0

    def adjust_for_ambient_noise(self, source, duration):
        pass

    def listen(self, source, timeout, phrase_time_limit):
        type(self).audio_count += 1
        if self.audio_count <= 2:
            return self.audio_count
        time.sleep(0.01)
        raise WaitTimeoutError('silence')


class VoiceToggleTests(unittest.TestCase):
    def setUp(self):
        FakeMic.opened = 0
        FakeMic.closed = 0
        FakeRecognizer.audio_count = 0
        self.fake_sr = types.ModuleType('speech_recognition')
        self.fake_sr.Recognizer = FakeRecognizer
        self.fake_sr.Microphone = FakeMic
        self.fake_sr.WaitTimeoutError = WaitTimeoutError
        self.fake_sr.UnknownValueError = UnknownValueError
        self.fake_sr.RequestError = RequestError

    def test_matching_full_keywords_and_arabic(self):
        self.assertEqual(system_actions.match_voice_action('please VOLUME UP'), 'Volume Up')
        self.assertEqual(system_actions.match_voice_action('ارفع الصوت!'), 'Volume Up')
        self.assertEqual(system_actions.match_voice_action('take a screenshot.'), 'Screenshot')
        self.assertIsNone(system_actions.match_voice_action('pastel paint'))
        self.assertIsNone(system_actions.match_voice_action('nonsense without commands'))

    def test_multiple_commands_with_single_microphone_session(self):
        listener = system_actions.ContinuousVoiceListener()
        heard = []
        ready = threading.Event()

        def on_result(action, report):
            heard.append(action)
            if len(heard) == 2:
                listener.stop()
                ready.set()

        def fake_transcribe(recognizer, audio, language):
            self.assertEqual(language, 'en-US')
            return {1: 'volume up', 2: 'next slide'}[audio]

        with patch.dict(sys.modules, {'speech_recognition': self.fake_sr}), \
             patch.object(system_actions, 'transcribe_google_https', fake_transcribe):
            self.assertTrue(listener.start(on_result, 'en-US'))
            self.assertTrue(ready.wait(timeout=2))
            listener._thread.join(timeout=2)
            self.assertFalse(listener.is_running())

        self.assertEqual(heard, ['Volume Up', 'Next Slide'])
        self.assertEqual(FakeMic.opened, 1)
        self.assertEqual(FakeMic.closed, 1)

    def test_off_discards_result_that_finishes_late(self):
        listener = system_actions.ContinuousVoiceListener()
        transcribing = threading.Event()
        resume_transcription = threading.Event()
        heard = []

        def fake_transcribe(recognizer, audio, language):
            transcribing.set()
            if not resume_transcription.wait(timeout=2):
                raise RuntimeError('test timed out')
            return 'volume up'

        with patch.dict(sys.modules, {'speech_recognition': self.fake_sr}), \
             patch.object(system_actions, 'transcribe_google_https', fake_transcribe):
            self.assertTrue(listener.start(lambda action, report: heard.append(action)))
            self.assertTrue(transcribing.wait(timeout=2))
            listener.stop()
            resume_transcription.set()
            listener._thread.join(timeout=2)
            self.assertFalse(listener.is_running())

        self.assertEqual(heard, [])
        self.assertEqual(FakeMic.closed, 1)

    def test_cannot_open_second_microphone_while_old_session_alive(self):
        class SlowRecognizer(FakeRecognizer):
            entered = threading.Event()
            release = threading.Event()

            def listen(self, source, timeout, phrase_time_limit):
                self.entered.set()
                self.release.wait(timeout=2)
                raise WaitTimeoutError('silence')

        self.fake_sr.Recognizer = SlowRecognizer
        listener = system_actions.ContinuousVoiceListener()
        try:
            with patch.dict(sys.modules, {'speech_recognition': self.fake_sr}):
                self.assertTrue(listener.start(lambda *_: None))
                self.assertTrue(SlowRecognizer.entered.wait(timeout=2))
                listener.stop()
                self.assertFalse(listener.start(lambda *_: None))
                SlowRecognizer.release.set()
                listener._thread.join(timeout=2)
                self.assertFalse(listener.is_running())
        finally:
            SlowRecognizer.release.set()
        self.assertEqual(FakeMic.opened, 1)
        self.assertEqual(FakeMic.closed, 1)



# A standalone cancellation case is kept outside the unittest class above so
# unittest discovery can run it without hardware even if imported elsewhere.
class InterruptibleCaptureTests(unittest.TestCase):
    def test_switch_off_interrupts_in_progress_microphone_read(self):
        entered = threading.Event()
        audio_closed = threading.Event()

        class MockStream:
            def read(self, frames):
                entered.set()
                time.sleep(0.005)
                return b'\0' * frames

            def close(self):
                audio_closed.set()

        class Mic:
            def __enter__(self):
                self.stream = MockStream()
                return self

            def __exit__(self, *_):
                self.stream.close()

        class Rec:
            def adjust_for_ambient_noise(self, source, duration):
                pass

            def listen(self, source, timeout, phrase_time_limit):
                while True:
                    source.stream.read(1024)

        sr = types.ModuleType('speech_recognition')
        sr.Recognizer = Rec
        sr.Microphone = Mic
        sr.WaitTimeoutError = WaitTimeoutError
        sr.UnknownValueError = UnknownValueError
        sr.RequestError = RequestError
        listener = system_actions.ContinuousVoiceListener()
        with patch.dict(sys.modules, {'speech_recognition': sr}):
            self.assertTrue(listener.start(lambda *_: self.fail('No commands should execute')))
            self.assertTrue(entered.wait(timeout=2))
            listener.stop()
            listener._thread.join(timeout=2)
            self.assertFalse(listener.is_running())
            self.assertTrue(audio_closed.is_set())


if __name__ == '__main__':
    unittest.main()
