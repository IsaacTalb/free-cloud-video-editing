"""Bounded private runtime diagnostic; no user script, no video render, no network."""
from __future__ import annotations
import json
import os
import platform
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from studio.runtime_pack import find_pack, install_pack
from studio.bootstrap import REQUIREMENTS
from studio.capture import launch_args
from studio.browser_libs import install_browser_libs,browser_env

LIB = re.compile(r'^lib[A-Za-z0-9_+.-]{1,100}\.so(?:\.[0-9]+)*$')


def analyze_browser_error(exc):
    message = str(exc).lower()
    if 'host system is missing dependencies' in message or 'error while loading shared libraries' in message:
        return 'missing_libraries'
    if 'glibc_' in message or 'glibcxx_' in message:
        return 'abi_mismatch'
    if 'no usable sandbox' in message or 'operation not permitted' in message or 'permission denied' in message:
        return 'permission'
    if 'executable doesn\'t exist' in message or 'no such file' in message:
        return 'missing_executable'
    if 'webgl2 unavailable' in message:
        return 'webgl_unavailable'
    if 'timeout' in message or 'timed out' in message:
        return 'timeout'
    if 'target page, context or browser has been closed' in message or 'signal=' in message:
        return 'browser_crash'
    return 'unknown'


def missing_libraries(binary):
    try:
        proc = subprocess.run(['ldd', str(binary)], capture_output=True, text=True, timeout=15, check=False, env=browser_env())
        names = []
        for line in proc.stdout.splitlines():
            match = re.match(r'\s*(\S+)\s*=>\s*not found\s*$', line)
            if match and LIB.fullmatch(match.group(1)):
                names.append(match.group(1))
        return sorted(set(names))[:30]
    except (OSError, subprocess.SubprocessError):
        return []


def inspect(runtime_dataset, voice_dataset):
    os_info = platform.freedesktop_os_release()
    report = {'os_id': os_info.get('ID','unknown'), 'os_version':os_info.get('VERSION_ID','unknown'),
              'python': f'{sys.version_info.major}.{sys.version_info.minor}', 'glibc': platform.libc_ver()[1],
              'browser_pack':'failed', 'browser':'not_run', 'missing_libraries':[], 'voice_pack':'failed', 'voice':'not_run'}
    try:
        folder=find_pack(runtime_dataset)
        path=install_pack(folder, REQUIREMENTS)
        install_browser_libs(folder)
        report['browser_pack']='ok'
        bins=sorted((path/'browsers').glob('chromium_headless_shell-*/**/chrome-headless-shell'))
        if not bins:
            bins=sorted((path/'browsers').glob('chromium_headless_shell-*/**/headless_shell'))
        if not bins:
            report['browser']='missing_executable'
        else:
            report['missing_libraries']=missing_libraries(bins[0])
            if report['missing_libraries']:
                report['browser']='missing_libraries'
            else:
                from playwright.sync_api import sync_playwright
                try:
                    with sync_playwright() as p:
                        with p.chromium.launch(executable_path=str(bins[0]),headless=True,args=launch_args(False),env=browser_env(),timeout=30_000) as browser:
                            page=browser.new_page()
                            report['browser']='ok' if page.evaluate("!!document.createElement('canvas').getContext('webgl2')") else 'webgl_unavailable'
                except Exception as e:
                    report['browser']=analyze_browser_error(e)
    except Exception:
        report['browser_pack']='failed'
    try:
        from studio.kitten_voice import find_voice_pack, install_voice_pack, PortableKittenSpeech
        pack=install_voice_pack(find_voice_pack(voice_dataset));report['voice_pack']='ok'
        with tempfile.TemporaryDirectory() as tmp:
            engine=PortableKittenSpeech(pack,'Danny')
            try:
                duration=engine.synthesize('A tiny robot waves hello.',Path(tmp)/'voice.wav')
                report['voice']='ok' if duration>0.5 else 'failed'
            finally:
                engine.close()
    except Exception:
        report['voice']='failed'
    return report
