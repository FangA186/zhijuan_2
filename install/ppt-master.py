"""Install the locked upstream Skill from Git; a local clone can seed an offline install."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import tarfile
import tempfile
import venv

ROOT = Path(__file__).resolve().parents[1]
LOCK = json.loads((ROOT / 'install/ppt-master.lock.json').read_text())
BASE = ROOT / '.runtime/ppt-master' / LOCK['commit']


def git(repo, *args):
    return subprocess.check_output(['git', '-C', str(repo), *args], text=True).strip()


def install(repo, wheels):
    BASE.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=BASE) as tmp:
        tmp = Path(tmp)
        if repo is None:
            repo = tmp / 'repo'
            subprocess.run(['git', 'clone', '--depth=1', '--filter=blob:none', '--no-checkout',
                            '--branch', 'v' + LOCK['version'], LOCK['repository'], str(repo)], check=True)
        if git(repo, 'rev-parse', LOCK['commit'] + ':' + LOCK['skill_path']) != LOCK['skill_tree']:
            raise ValueError('PPT Master source tree does not match lock')
        archive = tmp / 'skill.tar'
        git(repo, 'archive', '--output=' + str(archive), LOCK['commit'], LOCK['skill_path'])
        with tarfile.open(archive) as tar:
            tar.extractall(tmp, filter='data')
        skill = BASE / 'skills'
        if not skill.exists():
            os.rename(tmp / 'skills', skill)
    python = BASE / 'venv/bin/python3'
    if not python.exists():
        venv.EnvBuilder(with_pip=True).create(BASE / 'venv')
    args = ['--no-index', '--find-links', str(wheels)] if wheels else []
    subprocess.run([python, '-m', 'pip', 'install', '--only-binary=:all:', *args,
                    '-r', ROOT / 'install/ppt-master-requirements.lock'], check=True)
    subprocess.run([python, '-I', BASE / LOCK['skill_path'] / 'scripts/attribution_guard.py'], check=True)
    (BASE / 'installed.json').write_text(json.dumps(LOCK))
    print(f"PPT Master {LOCK['version']} ready: {BASE}")


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, help='Existing Git clone containing the locked commit')
    parser.add_argument('--wheelhouse', type=Path)
    opt = parser.parse_args()
    install(opt.source, opt.wheelhouse)
