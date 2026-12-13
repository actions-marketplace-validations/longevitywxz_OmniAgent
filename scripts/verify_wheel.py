"""Check the unique versioned release wheel against an LF or CRLF manifest."""
import hashlib
from pathlib import Path
import re
import sys


def verify(folder: Path, tag: str) -> None:
    if not re.fullmatch(r'v[0-9]+\.[0-9]+\.[0-9]+', tag):
        raise ValueError('Invalid tag')
    name = f'omniagent_evidence-{tag[1:]}-py3-none-any.whl'
    if list(folder.glob('*.whl')) != [folder/name]:
        raise ValueError('Expected exactly the release wheel')
    lines = (folder/'SHA256SUMS.txt').read_text('utf-8').splitlines()
    matches = [line for line in lines if line.endswith('  ' + name)]
    digest = hashlib.sha256((folder/name).read_bytes()).hexdigest()
    if matches != [digest + '  ' + name]:
        raise ValueError('Missing, ambiguous or incorrect wheel checksum')
    print(name, digest, 'OK')


if __name__ == '__main__':
    verify(Path.cwd(), sys.argv[1])
