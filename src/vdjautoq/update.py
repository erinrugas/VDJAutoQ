"""Update the wrapper from the official GitHub releases using the current venv."""
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPOSITORY = 'erinrugas/VDJAutoQ'
_VERSION = re.compile(r'v?(\d+)\.(\d+)\.(\d+)(?:(a|b|rc)(\d+)|-(alpha|beta|rc)\.(\d+))?')


def version_key(value):
    match = _VERSION.fullmatch(value)
    if not match:
        raise ValueError(f'Unsupported version: {value}')
    major, minor, patch, short, number, long, number2 = match.groups()
    stage = {'a': 0, 'alpha': 0, 'b': 1, 'beta': 1, 'rc': 2, None: 3}[short or long]
    return int(major), int(minor), int(patch), stage, int(number or number2 or 0)


def newest_release(releases, current, include_pre=False):
    """Never downgrade, ignore drafts, and respect the requested release channel."""
    installed = version_key(current)
    choices = []
    for release in releases:
        if release.get('draft'):
            continue
        tag = release.get('tag_name', '')
        try:
            key = version_key(tag)
        except ValueError:
            continue
        if not include_pre and (release.get('prerelease') or key[3] != 3):
            continue
        if key > installed:
            choices.append((key, release))
    return max(choices, key=lambda x: x[0])[1] if choices else None


def run_update(current, *, check_only=False, include_pre=False):
    gh = shutil.which('gh')
    uv = shutil.which('uv') or str(Path.home()/'.local/bin/uv')
    if not gh:
        print('Updater requires GitHub CLI (gh). Install it and run gh auth login.', file=sys.stderr)
        return 1
    try:
        # gh handles credentials for private repositories; no token stored by AutoQ.
        response = subprocess.check_output([gh, 'api', '--paginate', '--slurp',
            f'repos/{REPOSITORY}/releases'], text=True)
        releases = [release for page in json.loads(response) for release in page]
        pre = include_pre or version_key(current)[3] != 3
        release = newest_release(releases, current, pre)
        print(f'Installed: {current} | Channel: {"pre-release + stable" if pre else "stable"}')
        if release is None:
            print('No newer release found.')
            return 0
        tag = release['tag_name']
        print(f'Update available: {tag}')
        if check_only:
            return 0
        if sys.prefix == sys.base_prefix:
            raise RuntimeError('Refusing to modify system Python; install VDJAutoQ in its managed venv.')
        # Select the official universal wheel; never install a source archive or run install.sh.
        key = version_key(tag)
        suffix = ('a', 'b', 'rc', '')[key[3]]
        ver = '.'.join(str(x) for x in key[:3]) + (suffix + str(key[4]) if suffix else '')
        filename = f'vdjautoq-{ver}-py3-none-any.whl'
        assets = [a for a in release.get('assets', []) if a.get('name') == filename]
        if len(assets) != 1:
            raise RuntimeError(f'Release {tag} does not contain {filename}. No changes made.')
        with tempfile.TemporaryDirectory(prefix='autoq-update-') as td:
            subprocess.run([gh, 'release', 'download', tag, '--repo', REPOSITORY,
                '--pattern', filename, '--dir', td], check=True)
            wheel = Path(td)/filename
            if not wheel.is_file():
                raise RuntimeError('Release wheel was not downloaded.')
            # Optional GitHub-published asset digest. HTTPS/authentication are handled by gh.
            digest = assets[0].get('digest')
            if digest:
                import hashlib
                with wheel.open('rb') as stream:
                    actual = 'sha256:' + hashlib.file_digest(stream, 'sha256').hexdigest()
                if actual != digest:
                    raise RuntimeError('Release asset digest mismatch. No changes made.')
            subprocess.run([uv, 'pip', 'install', '--python', sys.executable,
                '--no-deps', '--upgrade', str(wheel)], check=True)
            actual_version = subprocess.check_output([sys.executable, '-c',
                'from importlib.metadata import version; print(version("vdjautoq"))'], text=True).strip()
            if version_key(actual_version) != key:
                raise RuntimeError(f'Installed version verification failed: {actual_version}')
        if version_key(actual_version) >= version_key('0.9.0a7'):
            try:
                subprocess.run([sys.executable, '-m', 'vdjautoq.cli', '--install-ui'], check=True)
            except (OSError, subprocess.CalledProcessError):
                print('Optional terminal UI installation failed. Retry with autoq --install-ui.',file=sys.stderr)
        print(f'Updated VDJAutoQ to {tag}. AI engines and music were not modified.')
        return 0
    except (OSError, ValueError, KeyError, RuntimeError, subprocess.CalledProcessError) as exc:
        print(f'Update failed: {exc}. Check gh auth status and your network connection.', file=sys.stderr)
        return 1
