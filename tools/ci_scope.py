"""Classify the tested Git tree for CI and CodeQL. Unknown changes require full CI."""
import os
import re
import subprocess
from pathlib import Path
from prepare_release import ROOT_FILES


def git(*args):
    return subprocess.check_output(['git', *args])


def classify(base, head):
    if os.environ['GITHUB_EVENT_NAME'] not in ('pull_request', 'push'):
        return []
    if not all(re.fullmatch('[0-9a-f]{40}', sha) for sha in (base, head)):
        return []
    if os.environ['GITHUB_EVENT_NAME'] == 'pull_request':
        if git('rev-parse', head + '^1').decode().strip() != base:
            return []
    if subprocess.call(['git', 'merge-base', '--is-ancestor', base, head]):
        return []
    # No rename detection: renames include a deletion and require full CI.
    changes = git('diff', '--raw', '-z', '--no-renames', base, head).split(b'\0')
    paths = []
    for meta, name in zip(changes[:-1:2], changes[1::2], strict=True):
        old, new, _, _, status = meta.split()
        path = os.fsdecode(name)
        if (old, new, status) not in ((b':100644', b'100644', b'M'),
                                      (b':000000', b'100644', b'A')):
            return []
        if path not in ROOT_FILES or not path.endswith('.md') or path.startswith('.github/'):
            return []
        paths.append(path)
    return paths


def main():
    base, head = os.environ.get('BASE_SHA', ''), os.environ['GITHUB_SHA']
    paths = classify(base, head)
    scope = 'docs' if paths else 'full'
    print('CI scope:', scope, *paths)
    if paths:
        subprocess.run(['git', 'diff', '--check', base, head], check=True)
        for name in paths:
            text = Path(name).read_text(encoding='utf-8')
            for link in re.findall(r'\]\(([^)#\s]+)(?:#[^)]*)?\)', text):
                if ':' not in link and not (Path(name).parent / link).exists():
                    raise SystemExit(f'{name}: missing link {link}')
    with open(os.environ['GITHUB_OUTPUT'], 'a') as output:
        print('scope=' + scope, file=output)


if __name__ == "__main__":
    main()
