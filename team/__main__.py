"""Manage accounts without putting passwords in arguments, or serve a single worker."""
import argparse
import getpass
import os
import sys

from .store import Store

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=['create','reset','serve','worker'])
    parser.add_argument('account', nargs='?')
    args = parser.parse_args()
    if args.action == 'worker':
        db=Store(os.getenv('OA_DATABASE','workspace-data/team.sqlite3'),os.getenv('OA_REDIS'))
        db.recover()
        db.run()
    elif args.action == 'serve':
        import uvicorn
        uvicorn.run('team.api:create', factory=True, host='127.0.0.1',port=8788,
                    proxy_headers=False,access_log=False,limit_concurrency=48,timeout_keep_alive=5)
    else:
        if not args.account or not sys.stdin.isatty():
            parser.error('请在交互终端提供账户名称。')
        first = getpass.getpass('Password (12–128): ')
        if first != getpass.getpass('Repeat: '):
            parser.error('密码不一致')
        try:
            Store(os.getenv('OA_DATABASE','workspace-data/team.sqlite3')).account(args.account,first,args.action=='reset')
        except ValueError as exc:
            parser.error(str(exc))
        print('OK')

if __name__ == '__main__':
    main()
