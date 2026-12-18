"""Final Edition regression tests without webcam, microphone or Windows."""
import unittest
from types import SimpleNamespace
from gesture_logic import select_tracking_hands, TwoFingerScrollEngine, ZoomGestureEngine
from test_optimization import hand_pose
from feature_modules import clean_settings
from system_actions import OfflineVoice


class FinalEditionTests(unittest.TestCase):
    def test_zoom_works_with_selected_right_hand(self):
        left = SimpleNamespace(landmark=hand_pose(shift_x=-.2))
        right = SimpleNamespace(landmark=hand_pose(shift_x=.2))
        labels = [('Left', .98), ('Right', .99)]
        found, _ = select_tracking_hands([left, right], labels, 'Right', True)
        self.assertEqual(found, [left, right])
        found, _ = select_tracking_hands([left, right], labels, 'Right', False)
        self.assertEqual(found, [right])

    def test_unrelated_second_hand_does_not_steal_preferred_pointer(self):
        left = SimpleNamespace(landmark=hand_pose(middle=True))
        right = SimpleNamespace(landmark=hand_pose())
        labels = [('Left', .98), ('Right', .99)]
        self.assertEqual(select_tracking_hands([left, right], labels, 'Right', True)[0], [right])
        self.assertEqual(select_tracking_hands([left, right], labels, 'Any', True)[0], [])

    def test_scroll_stationary_tracking_jitter(self):
        engine = TwoFingerScrollEngine()
        events = [engine.update(hand_pose(middle=True, shift_y=(i%2)*.001), i*.04)[1]
                  for i in range(150)]
        self.assertFalse(any(events))

    def test_zoom_stationary_after_one_large_movement(self):
        engine = ZoomGestureEngine(step=.055)
        a=hand_pose(); b=hand_pose(shift_x=.28)
        for t in (0,.08,.21): engine.update(a,b,t)
        events = [engine.update(a,hand_pose(shift_x=.55),.25+i*.04) for i in range(70)]
        self.assertEqual(sum(events), 1)

    def test_offline_setting_persists(self):
        self.assertEqual(clean_settings({'voice_language':'offline-en'})['voice_language'], 'offline-en')

    def test_offline_transcription_uses_local_pcm(self):
        class FakeRecognizer:
            def __init__(self,model,rate): self.rate=rate
            def AcceptWaveform(self,data): self.data=data
            def FinalResult(self): return '{"text":"next slide"}'
        engine = OfflineVoice.__new__(OfflineVoice)
        engine.model = object()
        engine.vosk = SimpleNamespace(KaldiRecognizer=FakeRecognizer)
        audio=SimpleNamespace(get_raw_data=lambda **kwargs: b'\x00\x00')
        self.assertEqual(engine.transcribe(audio),'next slide')


if __name__ == '__main__': unittest.main()
