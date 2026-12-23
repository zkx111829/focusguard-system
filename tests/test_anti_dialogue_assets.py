import unittest

from scripts.generate_anti_audio import OUTPUT_DIR, parse_scenes


class AntiDialogueAssetTests(unittest.TestCase):
    def test_every_keyword_is_spoken_and_has_cached_audio(self):
        scenes = parse_scenes()
        self.assertEqual(len(scenes), 90)
        self.assertEqual(len({scene['keyword'] for scene in scenes}), 15)
        for difficulty in (1, 2, 3):
            level_scenes = [
                scene for scene in scenes
                if scene['difficulty'] == difficulty
            ]
            self.assertEqual(len(level_scenes), 30)

        for scene_index, scene in enumerate(scenes):
            self.assertTrue(any(
                scene['keyword'] in line['text']
                for line in scene['lines']
            ), scene['keyword'])
            for line_index in range(1, len(scene['lines']) + 1):
                audio = OUTPUT_DIR / f'{scene_index:02d}_{line_index:02d}.mp3'
                self.assertTrue(audio.exists(), audio)
                self.assertGreater(audio.stat().st_size, 5_000, audio)
        for cue in ('cue_ready.mp3', 'cue_correct.mp3', 'cue_missed.mp3'):
            cue_path = OUTPUT_DIR / cue
            self.assertTrue(cue_path.exists(), cue_path)
            self.assertGreater(cue_path.stat().st_size, 5_000, cue_path)

    def test_hard_dialogues_are_longer_than_easy_dialogues(self):
        scenes = parse_scenes()
        easy = [scene for scene in scenes if scene['difficulty'] == 1]
        medium = [scene for scene in scenes if scene['difficulty'] == 2]
        hard = [scene for scene in scenes if scene['difficulty'] == 3]
        self.assertLess(
            sum(len(scene['lines']) for scene in easy),
            sum(len(scene['lines']) for scene in medium),
        )
        self.assertLess(
            sum(len(scene['lines']) for scene in medium),
            sum(len(scene['lines']) for scene in hard),
        )
        self.assertTrue(all(len(scene['lines']) >= 6 for scene in hard))


if __name__ == '__main__':
    unittest.main()
