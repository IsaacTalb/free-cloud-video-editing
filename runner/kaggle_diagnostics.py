"""Read-only, privacy-preserving classification of existing private Kaggle logs.

Only fixed categories leave the runner. Never echo notebook source, provider
responses, traceback text, credentials, or script content to public Actions.
"""
import contextlib
import io
import json
import os
import re
import sys

# Ordered, specific runtime signatures. Values are fixed safe explanations.
CATEGORIES = (
    (('offline runtime files not found',), 'Offline browser archive files missing from attached dataset.'),
    (('offline runtime python/platform mismatch',), 'Offline browser pack Python/platform mismatch.'),
    (('offline runtime archive checksum/size mismatch',), 'Offline browser archive checksum or size mismatch.'),
    (('offline runtime archive is missing or invalid', 'invalid offline runtime manifest'), 'Offline browser archive invalid.'),
    (('offline wheel installation failed', 'offline pack did not install all required'), 'Offline browser wheel installation failed.'),
    (('chromium/webgl2 unavailable', 'host system is missing dependencies', 'error while loading shared libraries'), 'Chromium or system libraries unavailable.'),
    (('ffmpeg and ffprobe are missing',), 'FFmpeg or ffprobe missing.'),
    (('kittentts voice pack not found',), 'KittenTTS archive files missing from attached dataset.'),
    (('kitten voice pack checksum/size mismatch', 'kitten voice pack archive checksum/size mismatch'), 'KittenTTS archive checksum or size mismatch.'),
    (('kitten voice pack does not match',), 'KittenTTS model/platform manifest mismatch.'),
    (('kitten voice archive is missing or invalid', 'kitten portable runtime is incomplete'), 'KittenTTS portable archive invalid or incomplete.'),
    (('kitten portable voice timed out',), 'KittenTTS subprocess timed out.'),
    (('kitten portable voice failed', 'kitten portable voice stopped'), 'KittenTTS subprocess initialization or synthesis failed.'),
    (('optional media dataset lacks studio-media.json',), 'Optional media dataset is missing its root studio-media.json manifest.'),
    (('invalid private media manifest', 'invalid private media id', 'invalid private media filename', 'invalid private media tags'), 'Private media manifest is invalid.'),
    (('private media file missing or unsafe',), 'Private media manifest references a missing or invalid file.'),
    (('private media checksum mismatch',), 'Private media file checksum does not match its manifest.'),
    (('private media file exceeds size limit',), 'Private media file exceeds its supported size limit.'),
    (('private media needs source and rights notes', 'authorized wav, mp3 or ogg'), 'Private media is missing required rights or source notes.'),
    (('unsupported category:', 'planned sfx asset missing or unauthorized'), 'Private sound effect category or asset is invalid.'),
    (('empty speech', 'no voiced samples after pause processing', 'paced narration is silent or invalid', 'kitten voice produced invalid or silent audio'), 'Narration preprocessing produced empty or silent audio.'),
    (('narration shot exceeds 25 seconds',), 'Narration shot exceeded 25 seconds; split the line.'),
    (('exceeds 90s cap',), 'Video duration exceeded the 90-second limit.'),
    (('final mp4 failed technical qa',), 'Final MP4 failed audio/video technical quality checks.'),
    (('ffmpeg encode failed', 'brokenpipeerror:', 'failed to decode audio:'), 'FFmpeg encoding or audio decoding failed.'),
    (('browser reported a page error', 'studio webgl renderer failed to initialize', 'page.evaluate:', 'targetclosederror:', 'page.goto:'), 'Browser animation failed during rendering.'),
    (('schemaerror:',), 'Shot plan failed schema validation.'),
    (('failed to resolve', 'name resolution', 'dependency download failed'), 'Network dependency download failed; attach offline runtime.'),
    (('no module named', 'modulenotfounderror'), 'Python module missing in Kaggle runtime.'),
    (('no space left on device',), 'Kaggle storage exhausted.'),
    (('out of memory', 'memoryerror'), 'Kaggle memory exhausted.'),
    (('permissionerror:', 'permission denied'), 'Kaggle runtime file permission error.'),
    (('file not found', 'filenotfounderror'), 'Kaggle runtime file not found.'),
)
UNKNOWN = 'Kaggle error unclassified; use private CLI kernels logs.'


def classify(logs):
    if not isinstance(logs, str) or not logs.strip():
        return 'Kaggle log unavailable; inspect the private notebook.'
    # Prefer terminal exception lines to source lines (which can contain code).
    try:
        entries = json.loads(logs)
        if isinstance(entries, list):
            logs = '\n'.join(e.get('data', '') for e in entries
                             if isinstance(e, dict) and isinstance(e.get('data'), str))
    except (ValueError, TypeError):
        pass
    lines = [s.strip().lower() for s in logs.splitlines()]
    terminal = [s for s in lines if re.match(r'^(?:[\w.]*?(?:error|exception):)', s)]
    warnings = [s for s in lines if re.match(r'^(?:warning:|fatal:)', s)]
    # Prefer the actual final exception over unrelated warnings.
    for relevant in ('\n'.join(reversed(terminal)), '\n'.join(warnings)):
        for signatures, explanation in CATEGORIES:
            if any(s in relevant for s in signatures):
                return explanation
    # If still unknown, only emit fixed stage labels from allowlisted
    # traceback paths. Never expose arbitrary exception message or filenames.
    stages = (
        ('/studio/media.py', 'optional media preparation'),
        ('/studio/audio/pacing.py', 'narration pacing'),
        ('/studio/audio/mixer.py', 'audio mixing'),
        ('/studio/audio/sfx_library.py', 'sound effects'),
        ('/studio/capture.py', 'browser frame capture'),
        ('/studio/kitten_voice.py', 'KittenTTS synthesis'),
        ('/studio/pipeline.py', 'studio pipeline'),
        ('/studio/schema.py', 'shot validation'),
    )
    for line in reversed(lines):
        if not re.match(r'^file "[^"]+", line \d+', line):
            continue
        for suffix, stage in stages:
            if suffix + '"' in line:
                return 'Kaggle error during ' + stage + '; inspect private CLI logs.'
    return UNKNOWN


def diagnose(api, kernel):
    try:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            return classify(api.kernels_logs(kernel))
    except Exception:
        return 'Kaggle log unavailable; inspect the private notebook.'


def inspect_dataset(api, ref, archive, label):
    """Read file metadata only, expose booleans for known pack paths."""
    if not re.fullmatch(r'[A-Za-z0-9_-]+/[A-Za-z0-9_-]+', ref or ''):
        return label + ': dataset reference missing or invalid.'
    names = set()
    token = None
    try:
        for _ in range(20):
            page = api.dataset_list_files(ref, page_token=token, page_size=100)
            if page.error_message:
                return label + ': file listing unavailable.'
            names.update(str(item.name) for item in page.files)
            token = page.next_page_token
            if not token:
                break
    except Exception:
        return label + ': file listing unavailable.'
    expected = (archive, archive + '.sha256')
    container = archive + '.pack'
    root = [name in names for name in expected]
    nested = [any(path.endswith('/' + name) for path in names) for name in expected]
    unpacked = any(path.endswith(('runtime.json','kitten.json')) or '/wheelhouse/' in '/' + path or '/browsers/' in '/' + path or '/model/' in '/' + path for path in names)
    renamed = any(archive.split('.')[0] in path and path not in expected for path in names)
    return (f'{label}: archive at root={root[0]}, checksum at root={root[1]}, '
            f'nested archive={nested[0]}, nested checksum={nested[1]}, pack at root={container in names}, '
            f'unpacked content={unpacked}, similar filename={renamed}, more pages={bool(token)}.')


def inspect_media_dataset(api, ref):
    """Check only expected manifest presence, not user filenames or contents."""
    if not ref:
        return 'Optional media dataset not configured.'
    if not re.fullmatch(r'[A-Za-z0-9_-]+/[A-Za-z0-9_-]+', ref):
        return 'Optional media dataset reference invalid.'
    try:
        token = None
        root = nested = False
        for _ in range(20):
            page = api.dataset_list_files(ref, page_token=token, page_size=100)
            if page.error_message:
                return 'Optional media dataset file listing unavailable.'
            for item in page.files:
                name = str(item.name)
                root = root or name == 'studio-media.json'
                nested = nested or name.endswith('/studio-media.json')
            token = page.next_page_token
            if not token:
                break
        return f'Optional media dataset: manifest at root={root}, nested={nested}, more pages={bool(token)}.'
    except Exception:
        return 'Optional media dataset file listing unavailable.'


def main():
    owner, job_id = os.getenv('KAGGLE_OWNER', ''), os.getenv('JOB_ID', '')
    if not re.fullmatch(r'[A-Za-z0-9_-]+', owner) or not re.fullmatch(r'[a-f0-9]{12}', job_id):
        print('Invalid Kaggle owner or job ID.', file=sys.stderr)
        return 1
    try:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            from kaggle.api.kaggle_api_extended import KaggleApi
            api = KaggleApi()
            api.authenticate()
            result = diagnose(api, owner + '/cloud-video-' + job_id)
            runtime = inspect_dataset(api, os.getenv('KAGGLE_RUNTIME_DATASET'), 'studio-runtime.tar.gz', 'Browser dataset')
            voice = inspect_dataset(api, os.getenv('KAGGLE_KITTEN_DATASET'), 'kitten-nano-english.tar.gz', 'Voice dataset')
            media_ref = os.getenv('KAGGLE_MEDIA_DATASET')
            media = inspect_media_dataset(api, media_ref)
        print(result)
        print(runtime)
        print(voice)
        print(media)
        return 0
    except Exception:
        print('Kaggle diagnostic authentication or access failed.', file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
