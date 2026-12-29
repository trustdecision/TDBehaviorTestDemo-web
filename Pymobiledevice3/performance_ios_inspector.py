"""Run the real-sensor performance suite using the shared Inspector implementation."""
from pathlib import Path
from importlib.util import find_spec
import argparse
import asyncio
import os
import runpy
import sys

if __name__ == '__main__':
    if find_spec('pymobiledevice3') is None:
        local_python = Path(__file__).resolve().parent / '.venv' / 'bin' / 'python'
        if local_python.is_file() and os.environ.get('TD_PYMOBILE_VENV') != '1':
            os.execve(local_python, [str(local_python), *sys.argv],
                      {**os.environ, 'TD_PYMOBILE_VENV': '1'})
        raise SystemExit('缺少 pymobiledevice3；请先按 Pymobiledevice3/README.md 安装到本目录 .venv')
    if not {'-h', '--help'} & set(sys.argv[1:]):
        from device_selection import select_iphone
        parser = argparse.ArgumentParser(add_help=False)
        parser.add_argument('--udid')
        parser.add_argument('--output')
        options, _ = parser.parse_known_args()
        serial = asyncio.run(select_iphone(options.udid))
        if not options.udid:
            sys.argv.extend(['--udid', serial])
        if not options.output:
            output = (Path(__file__).resolve().parents[2] / 'doc' /
                      f'TDBehavior-Web-iOS-Safari-{serial[:8]}-真实传感器性能测试原始数据.json')
            sys.argv.extend(['--output', str(output)])
    source = Path(__file__).resolve().parents[1] / 'Selenium' / 'performance_ios_inspector.py'
    runpy.run_path(str(source), run_name='__main__')
