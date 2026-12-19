"""Build a new ZIP exclusively from bytes that match a successful pinned check."""
import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import zipfile

from .delivery import inspect_delivery


def prepare(policy, bundle, *, expected_task_sha):
    if not expected_task_sha:
        raise ValueError('The host must supply a pre-execution task digest.')
    result = inspect_delivery(policy,bundle,expected_task_sha=expected_task_sha)
    if not result['allowed']:
        return result,None
    stream = BytesIO()
    with zipfile.ZipFile(stream,'w') as archive:
        for name in ('report.json','report.csv','report.md'):
            with (Path(bundle)/name).open('rb') as src:
                data = src.read(4*1024*1024+1)
            if sha256(data).hexdigest()!=result['files_sha'][name]:
                return dict(allowed=False,status='REVIEW',code='FILE_CHANGED',file=name),None
            archive.writestr(zipfile.ZipInfo(name),data)
    payload = stream.getvalue()
    return dict(result,archive_sha=sha256(payload).hexdigest()),payload


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    for field in ['policy','bundle','expected-task-sha','out']:
        parser.add_argument('--'+field,required=True)
    args=parser.parse_args(argv)
    try:
        dest=Path(args.out)
        if dest.resolve().is_relative_to(Path(args.bundle).resolve()):
            raise ValueError('Output belongs outside the bundle')
        result,data=prepare(args.policy,args.bundle,expected_task_sha=args.expected_task_sha)
        if result['allowed']:
            with dest.open('xb') as f:
                f.write(data)
            if dest.read_bytes()!=data:
                raise ValueError('ZIP failed readback')
    except (OSError,ValueError):
        result=dict(allowed=False,status='REVIEW',code='PACKAGE_ERROR')
    print(json.dumps(result))
    return 0 if result['allowed'] else 1


if __name__=='__main__':
    raise SystemExit(main())
