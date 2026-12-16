"""Run a native ARD client in isolation and report its Windows fault module."""
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import time
import traceback
from datetime import datetime, timezone
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parent
CLIENT = ROOT / 'ard_stack.exe'


def report_event(pid, log):
    query = ("*[System[Provider[@Name='Application Error'] and EventID=1000 and "
             "TimeCreated[timediff(@SystemTime) <= 180000]] and "
             "EventData[Data[@Name='AppName']='ard_stack.exe']]")
    for attempt in range(5):
        if attempt:
            time.sleep(2)
        result = subprocess.run([str(Path(os.environ['SystemRoot']) / 'System32/wevtutil.exe'),
                                 'qe', 'Application', '/q:' + query, '/rd:true', '/c:5',
                                 '/f:xml', '/e:Events', '/uni:true'],
                                capture_output=True, timeout=15)
        if result.returncode or not result.stdout:
            continue
        root = ElementTree.fromstring(result.stdout.decode('utf-16').lstrip('\ufeff'))
        for event in root:
            fields = {item.get('Name'): item.text for item in event.findall('.//{*}Data')}
            if int(fields.get('ProcessId') or '0', 0) == pid:
                for key in ('ModuleName', 'ModuleVersion', 'ExceptionCode'):
                    print(key, fields.get(key), file=log)
                return
    print('No matching Windows Application Error event', file=log)


def run(log):
    from test_windows_arrays import verified_driver_path
    verified_driver_path()
    expected = (ROOT / 'stack.sha256').read_text().split()[0]
    if hashlib.sha256(CLIENT.read_bytes()).hexdigest() != expected:
        raise RuntimeError('Native client hash mismatch')
    for mode in ('explicit', 'implicit'):
        print('START', mode, file=log, flush=True)
        with subprocess.Popen([str(CLIENT), mode], stdout=log, stderr=subprocess.STDOUT) as child:
            try:
                code = child.wait(timeout=120)
            except subprocess.TimeoutExpired:
                child.kill()
                raise
        print(mode, 'exit', hex(code & 0xffffffff), file=log, flush=True)
        print(mode, "PASS" if not code else f"FAIL (0x{code & 0xffffffff:08x})", flush=True)
        if code:
            if code & 0x80000000:
                report_event(child.pid, log)
            return 1
    return 0


if __name__ == '__main__':
    logs = ROOT / 'logs'
    logs.mkdir(exist_ok=True)
    path = logs / datetime.now(timezone.utc).strftime('stack-%Y%m%dT%H%M%S.%fZ.log')
    print('Log', path)
    with path.open('x', encoding='utf8', buffering=1) as output:
        try:
            status = run(output)
        except Exception:
            traceback.print_exc(file=output)
            status = 1
        summary = 'FAIL ARD stack' if status else 'PASS ARD stack'
        print(summary, file=output)
        print(summary)
    sys.exit(status)
