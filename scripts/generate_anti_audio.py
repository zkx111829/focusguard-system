"""Generate cached neural-voice audio for the anti-interference dialogues."""

from __future__ import annotations

import argparse
import asyncio
import json
from pathlib import Path

import edge_tts

try:
    from scripts.anti_dialogue_content import DIFFICULTY_DIALOGUES
except ModuleNotFoundError:
    from anti_dialogue_content import DIFFICULTY_DIALOGUES


ROOT = Path(__file__).resolve().parents[1]
OUTPUT_DIR = ROOT / 'static' / 'audio' / 'anti_dialogues'
MANIFEST_PATH = OUTPUT_DIR / 'manifest.json'
DATA_PATH = ROOT / 'static' / 'data' / 'anti_dialogues.json'
VOICES = {
    'F': 'zh-CN-XiaoxiaoNeural',
    'M': 'zh-CN-YunxiNeural',
}
EXTRA_AUDIO = {
    'cue_ready.mp3': ('准备听辨。请注意听接下来的对话。', VOICES['F']),
    'cue_correct.mp3': ('捕捉成功。请继续听完这段对话。', VOICES['F']),
    'cue_missed.mp3': ('这一轮没有捕捉到目标词。', VOICES['F']),
}


def parse_scenes():
    scenes = []
    for difficulty in (1, 2, 3):
        for variant, scene in enumerate(DIFFICULTY_DIALOGUES[difficulty], start=1):
            keyword = scene['keyword']
            lines = scene['lines']
            if not lines or not any(keyword in line['text'] for line in lines):
                raise RuntimeError(f'Invalid dialogue scene for keyword: {keyword}')
            scenes.append({
                'difficulty': difficulty,
                'variant': variant,
                'keyword': keyword,
                'lines': lines,
            })
    return scenes


async def generate_line(item, semaphore, force):
    scene_index, line_index, line = item
    output = OUTPUT_DIR / f'{scene_index:02d}_{line_index:02d}.mp3'
    if output.exists() and output.stat().st_size > 1_000 and not force:
        return {'file': output.name, 'keyword': '', 'skipped': True}

    async with semaphore:
        last_error = None
        for attempt in range(3):
            try:
                communicate = edge_tts.Communicate(
                    line['text'],
                    VOICES[line['speaker']],
                    rate='+0%',
                    pitch='+0Hz',
                    volume='+0%',
                )
                await communicate.save(str(output))
                return {
                    'file': output.name,
                    'speaker': line['speaker'],
                    'voice': VOICES[line['speaker']],
                    'text': line['text'],
                    'skipped': False,
                }
            except Exception as exc:
                last_error = exc
                await asyncio.sleep(0.8 * (attempt + 1))
        raise RuntimeError(f'Failed to generate {output.name}: {last_error}')


async def generate_extra(name, text, voice, semaphore, force):
    output = OUTPUT_DIR / name
    if output.exists() and output.stat().st_size > 1_000 and not force:
        return {'file': name, 'skipped': True}
    async with semaphore:
        communicate = edge_tts.Communicate(
            text,
            voice,
            rate='+0%',
            pitch='+0Hz',
            volume='+0%',
        )
        await communicate.save(str(output))
        return {'file': name, 'skipped': False}


async def main_async(force):
    scenes = parse_scenes()
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    DATA_PATH.parent.mkdir(parents=True, exist_ok=True)
    items = [
        (scene_index, line_index, line)
        for scene_index, scene in enumerate(scenes)
        for line_index, line in enumerate(scene['lines'], start=1)
    ]
    semaphore = asyncio.Semaphore(4)
    generated = await asyncio.gather(*(
        generate_line(item, semaphore, force) for item in items
    ))
    generated += await asyncio.gather(*(
        generate_extra(name, text, voice, semaphore, force)
        for name, (text, voice) in EXTRA_AUDIO.items()
    ))

    manifest = {
        'voices': VOICES,
        'scenes': [
            {
                'index': scene_index,
                **scene,
                'audio': [
                    f'{scene_index:02d}_{line_index:02d}.mp3'
                    for line_index in range(1, len(scene['lines']) + 1)
                ],
            }
            for scene_index, scene in enumerate(scenes)
        ],
    }
    MANIFEST_PATH.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2),
        encoding='utf-8',
    )
    DATA_PATH.write_text(
        json.dumps({'voices': VOICES, 'scenes': manifest['scenes']}, ensure_ascii=False),
        encoding='utf-8',
    )
    print(f'Generated: {sum(not item.get("skipped") for item in generated)}')
    print(f'Cached: {sum(bool(item.get("skipped")) for item in generated)}')
    print(f'Manifest: {MANIFEST_PATH}')
    print(f'Data: {DATA_PATH}')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--force', action='store_true', help='Regenerate existing files')
    args = parser.parse_args()
    asyncio.run(main_async(args.force))


if __name__ == '__main__':
    main()
