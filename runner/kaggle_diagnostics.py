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
    relevant = '\n'.join(s for s in lines if re.match(r'^(?:[\w.]*?(?:error|exception):|warning:|fatal:)', s))
    for signatures, explanation in CATEGORIES:
        if any(s in relevant for s in signatures):
            return explanation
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
        print(result)
        print(runtime)
        print(voice)
        return 0
    except Exception:
        print('Kaggle diagnostic authentication or access failed.', file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
