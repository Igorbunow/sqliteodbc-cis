"""Compare message retrieval and shared ARD restoration on disposable connections."""
import argparse
from contextlib import redirect_stderr, redirect_stdout
import ctypes as C
from datetime import datetime, timezone
from pathlib import Path
import sys
import traceback

import test_windows_arrays as arrays
from test_windows_diagnostics import API, SQL_DIAG_MESSAGE_TEXT, SQL_ERROR, SQL_INFO, SQL_SUCCESS, run_group
from test_windows_odbc import DRIVER, I, L, ODBC, P, S, U, require, textbuf
from test_windows_trace import ROOT, verified_driver

VERSIONS = (2, 3, 380)
MESSAGES = {
    'CatalogMode': (2, 'Invalid CatalogMode: use Auto, Standard or Main'),
    'QueryTimeout': (2, 'Invalid QueryTimeout (seconds)'),
    'missing_ascii': (3, 'no such table: missing_ascii (1)'),
    'truncat': (3, 'data right truncated'),
}


def matched_table(option):
    """Match the ASCII length of the connection error with a statement error."""
    width = len(MESSAGES[option][1]) - len('no such table:  (1)')
    return 'missing'.ljust(width, '_')


for option in ('CatalogMode', 'QueryTimeout'):
    name = matched_table(option)
    MESSAGES[name] = (3, f'no such table: {name} (1)')


class LengthAudit(API):
    """Keep the original strict checks and verify clients can retry the read."""

    def check_message_field_lengths(self, typ, h, msg, length, null_field, short_field):
        super().check_message_field_lengths(typ, h, msg, length, null_field, short_field)
        self.probe = null_field
        self.short_bytes = short_field[2]

    def boundaries(self, typ, h, fragment, full):
        """Compare field byte counts with record character counts through exact fit."""
        _, state, native, msg, length = full
        expected = length * self.unit
        before = len(self.status_errors)
        previous = None
        for capacity in range(1, length + 3):
            size = capacity * self.unit
            field = self.field(typ, h, SQL_DIAG_MESSAGE_TEXT, cap=size)
            record = self.rec(typ, h, cap=capacity)
            if (field[0], field[2]) != previous:
                print('BOUNDARY', self.label, fragment, 'capacity bytes', size,
                      'rc', field[0], 'reported bytes', field[2], 'expected', expected)
                previous = field[0], field[2]
            rc = SQL_INFO if capacity <= length else SQL_SUCCESS
            prefix = msg[:capacity - 1]
            detail = f'{self.label} {fragment} capacity={capacity}'
            require(record == (rc, state, native, prefix, length), f'{detail} record {record!r}')
            require(field[1] == prefix, f'{detail} field {field!r}')
            # Keep collecting retries after a false success, but fail the group.
            if rc == SQL_INFO and field[0] == SQL_SUCCESS:
                error = f'{detail} expected SQL_SUCCESS_WITH_INFO, got SQL_SUCCESS {field!r}'
                print('TRUNCATION STATUS ERROR', error)
                self.status_errors.append(error)
            else:
                require(field[0] == rc, f'{detail} field {field!r}')
            # The base audit already validated the short A result against W on this handle.
            if field[2] != expected:
                require(rc == SQL_INFO and self.wide_peer and field[2] == self.short_bytes,
                        f'{detail} unexpected field length {field[2]}')
                wide = self.wide_peer.field(typ, h, SQL_DIAG_MESSAGE_TEXT, cap=2 * capacity)
                require(wide == (field[0], prefix, 2 * length), f'{detail} W field {wide!r}')
        outcome = 'PASS' if len(self.status_errors) == before else 'FAIL'
        print(outcome, 'field boundaries', self.label, fragment, length + 2, 'capacities')

    def check_record(self, typ, h, fragment):
        full = super().check_record(typ, h, fragment)
        if fragment not in MESSAGES:  # Extra direct-only repeated connection check.
            return full
        _, state, native, msg, n = full
        require((typ, msg) == MESSAGES[fragment], f'Unexpected scenario {typ} {msg!r}')
        field = SQL_DIAG_MESSAGE_TEXT
        expected = n * self.unit
        # The same ASCII message is used in every encoding and ODBC version.
        # The first call probes byte length. Retry even if the manager
        # overestimates it. A complete field must always report exact bytes.
        if self.sweep:
            self.boundaries(typ, h, fragment, full)
        repeated = self.field(typ, h, field, cap=0, null=True)
        require(repeated == self.probe, f'Length query changed: {self.probe!r} -> {repeated!r}')
        probed = repeated[2]
        for size in sorted({expected + self.unit, probed + self.unit}):
            actual = self.field(typ, h, field, cap=size)
            require(actual == (SQL_SUCCESS, msg, expected), f'Field retry {size}: {actual!r}')
        require(self.rec(typ, h, cap=n + 1) == full, 'Exact-size SQLGetDiagRec retry')
        if self.wide_peer:
            require(self.wide_peer.rec(typ, h) == full, 'Same-handle A/W records disagree')
            wide = self.wide_peer.field(typ, h, field, cap=2 * (n + 1))
            require(wide == (SQL_SUCCESS, msg, 2 * n), f'W field retry {wide!r}')
        print('RETRY', self.label, fragment, 'state', state, 'native', native,
              'record chars', n, 'probe bytes', probed, 'full bytes', expected)
        self.checked.append(fragment)
        return full


def matched_errors(api, version):
    api.label = f'Driver Manager ODBC{version} {api.mode}'
    with api.handle(1) as env:
        api.ok(api.setenv(env, 200, P(version), 0), 'set ODBC version')
        for option in ('QueryTimeout', 'CatalogMode'):
            api.invalid_option = option
            with api.handle(2, env) as dbc:
                require(api.connection(dbc, ':memory:', 'Invalid') == SQL_ERROR,
                        f'{option} accepted invalid value')
                api.check_record(2, dbc, option)
                api.ok(api.connection(dbc, ':memory:'), 'connect')
                try:
                    with api.handle(3, dbc) as st:
                        name = matched_table(option)
                        api.fail_sql(st, name)
                        api.check_record(3, st, name)
                finally:
                    api.ok(api.disconnect(dbc), 'disconnect')
    require(len(api.checked) == 4, 'Incomplete matched comparisons')
    print('PASS matched retries', api.label, len(api.checked))
    require(not api.status_errors, f'Truncation status errors: {api.status_errors}')


def diagnostics(lib, route, version, reports, sweep=False, matched=False):
    direct, mode = route.startswith('direct'), route[-1]
    peer = API(lib, 'W', False) if route == 'manager-A' else None
    api = LengthAudit(lib, mode, direct, wide_peer=peer, ansi_field_reports=reports)
    if sys.platform != 'win32':
        # CatalogMode validation is Windows-only.
        api.invalid_option = 'QueryTimeout'
    api.sweep = sweep
    api.status_errors = []
    api.checked = []
    if matched:
        return matched_errors(api, version)
    completed = []

    def run(label, check):
        check()
        completed.append(label)

    run_group(api, version, ':memory:', run, missing_table='missing_ascii')
    require(api.checked == [api.invalid_option, 'missing_ascii', 'truncat']
            and len(completed) == 4, 'Incomplete diagnostics')
    print('PASS diagnostic retries', route, version, len(api.checked))
    require(not api.status_errors, f'Truncation status errors: {api.status_errors}')


def interrupted(api, dbc, lib, count):
    """Exercise the client cleanup path after one or both associations."""
    assign = lib.SQLSetStmtAttrW
    assign.restype, assign.argtypes = S, [P, I, P, I]
    attr = lib.SQLGetStmtAttrW
    attr.restype, attr.argtypes = S, [P, I, P, I, P]

    def current(st):
        desc = P()
        api.ok(attr(st, 10010, C.byref(desc), C.sizeof(desc), None), 3, st, 'Read ARD')
        require(desc.value, 'Missing ARD')
        return desc.value

    class StopWork(Exception):
        pass

    with api.handle(3, dbc) as first, api.handle(3, dbc) as second:
        statements = (first, second)
        before = [current(st) for st in statements]
        require(before[0] != before[1], 'Distinct automatic ARDs required')
        try:
            with arrays.row_descriptor(api, dbc, assign, True, None) as (shared, attached):
                for st in statements[:count]:
                    api.ok(assign(st, 10010, shared, 0), 3, st, 'Attach shared ARD')
                    attached.append(st)
                    require(current(st) == shared.value, 'ARD association')
                raise StopWork
        except StopWork:
            pass
        require(before == [current(st) for st in statements], 'Early-exit ARD identity')
        values = [(I(), L()) for _ in statements]
        for i, st in enumerate(statements):
            value, length = values[i]
            api.exec(st, f'SELECT {40 + i}')
            api.ok(api.bind(st, 1, 4, C.byref(value), 4, C.byref(length)), 3, st, 'Bind after exit')
            api.ok(api.fetch(st), 3, st, 'Fetch after exit')
            require((value.value, length.value) == (40 + i, 4), 'Statement reuse after exit')
    print('PASS early exit after', count, 'attachments')


def descriptor_recovery(api, dbc, lib, peer_role, action):
    """Restore both automatic descriptors after a real SQL error or cancellation."""
    ard, apd = 10010, 10011

    def function(name, *args):
        f = getattr(lib, name)
        f.restype, f.argtypes = S, args
        return f

    assign = function('SQLSetStmtAttrW', P, I, P, I)
    attr = function('SQLGetStmtAttrW', P, I, P, I, P)
    request = function('SQLParamData', P, P)
    cancel = function('SQLCancel', P)

    def current(st, role):
        desc = P()
        api.ok(attr(st, role, C.byref(desc), C.sizeof(desc), None), 3, st, 'Read descriptor')
        require(desc.value, f'Missing descriptor {role}')
        return desc.value

    def bind_input(st, value, length):
        api.ok(api.param(st, 1, 1, 4, 4, 10, 0, C.byref(value), 4, C.byref(length)),
               3, st, 'Bind integer parameter')

    label = f'APD/{"ARD" if peer_role == ard else "APD"} {action}'
    print('START recovery', label, flush=True)
    with api.handle(3, dbc) as owner, api.handle(3, dbc) as peer:
        targets = ((owner, apd), (peer, peer_role))
        before = [current(st, role) for st, role in targets]
        require(before[0] != before[1], 'Automatic descriptors must be distinct')
        shared, attached = P(), []
        api.ok(api.alloc(4, dbc, C.byref(shared)), 2, dbc, 'Allocate descriptor')
        try:
            for st, role in targets:
                api.ok(assign(st, role, shared, 0), 3, st, 'Attach shared descriptor')
                attached.append((st, role))
                require(current(st, role) == shared.value, 'Shared descriptor identity')
            if action == 'error':
                rc = api.direct['W'](owner, textbuf('SELECT * FROM missing_recovery', 'W'), -3)
                records = api.diagnostics(3, owner)
                require(rc == SQL_ERROR and records and 'missing_recovery' in records[0][2],
                        f'Unexpected SQL error {rc} {records}')
                print('Expected SQL error', records[0], flush=True)
            else:
                value, size, token = I(159), L(-2), P()
                bind_input(owner, value, size)
                rc = api.direct['W'](owner, textbuf('SELECT ?', 'W'), -3)
                api.ok(rc, 3, owner, 'Start deferred input', allowed=(99,))
                try:
                    rc = request(owner, C.byref(token))
                    api.ok(rc, 3, owner, 'Request deferred input', allowed=(99,))
                    require(token.value == C.addressof(value), 'Wrong deferred input token')
                finally:
                    api.ok(cancel(owner), 3, owner, 'Cancel deferred input')
        finally:
            # Never release a descriptor through the manager if detach fails.
            for st, role in reversed(attached):
                api.ok(assign(st, role, None, 0), 3, st, 'Restore automatic descriptor')
            api.ok(api.free(4, shared), 4, shared, 'Free detached descriptor')
        require(before == [current(st, role) for st, role in targets], 'Descriptor identity changed')
        buffers = [(I(n), L(4), I(), L()) for n in (41, 42)]
        for (st, _), (value, size, out, length) in zip(targets, buffers):
            bind_input(st, value, size)
            api.ok(api.bind(st, 1, 4, C.byref(out), 4, C.byref(length)), 3, st, 'Bind result')
            api.exec(st, 'SELECT ?')
            api.ok(api.fetch(st), 3, st, 'Fetch after recovery')
        require([(out.value, n.value) for _, _, out, n in buffers] == [(41, 4), (42, 4)],
                'Wrong data after descriptor recovery')
    print('PASS recovery', label, 'identities restored, values 41 42', flush=True)


def descriptors(lib, managed, version, recovery=False):
    api = ODBC(lib) if managed else arrays.direct_driver(lib)
    connect = api.driverconnect['W'] if managed else api.open
    text = ('DRIVER={' + DRIVER + '};' if managed else '') + 'Database=:memory:;'
    with api.handle(1) as env:
        api.ok(api.setenv(env, 200, P(version), 0), 1, env, 'Version')
        with api.handle(2, env) as dbc:
            api.ok(connect(dbc, None, textbuf(text, 'W'), -3, None, 0, None, 0), 2, dbc, 'Connect')
            try:
                if managed:
                    out, n = C.create_string_buffer(128), S()
                    info = lib.SQLGetInfoW
                    info.restype, info.argtypes = S, [P, U, P, S, C.POINTER(S)]
                    api.ok(info(dbc, 171, out, len(out), C.byref(n)), 2, dbc, 'SQL_DM_VER')
                    print('SQL_DM_VER', out.raw[:n.value].decode('utf-16-le'))
                if recovery:
                    for role in (10011, 10010):
                        for action in ('error', 'cancel'):
                            descriptor_recovery(api, dbc, lib, role, action)
                    return
                # Never free a still-shared descriptor through the Windows manager.
                for detach in ((True,) if managed else (True, False)):
                    route = ('manager' if managed else 'direct') + (' explicit' if detach else ' implicit')
                    for variant in arrays.ARD_PROBES:
                        label = 'normal' if variant == 'implicit' else variant
                        arrays.shared_rows(api, dbc, lib, detach, f'{route} {version} {label}',
                                           probe=variant)
                for count in (1, 2):
                    interrupted(api, dbc, lib, count)
            finally:
                api.ok(api.disconnect(dbc), 2, dbc, 'Disconnect')


def parse_args():
    parser = argparse.ArgumentParser()
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument('--package', help='Installed Windows package directory name')
    source.add_argument('--library', type=Path, help='Direct Linux Unicode driver')
    parser.add_argument('--ansi-library', type=Path, help='Additional direct Linux ANSI driver')
    parser.add_argument('--allow-dm-ansi-field-length', action='store_true')
    parser.add_argument('--field-boundaries', action='store_true',
                        help='Compare diagnostic fields and records at every whole-character capacity')
    parser.add_argument('--manager-boundaries-only', action='store_true',
                        help='Sweep Windows manager A/W diagnostics only, skipping DLL and ARD tests')
    parser.add_argument('--matched-errors', action='store_true',
                        help='Compare manager connection and statement errors of equal length')
    parser.add_argument('--descriptor-recovery-only', action='store_true',
                        help='Check explicit ARD/APD restoration after SQL errors and cancellation')
    args = parser.parse_args()
    if args.descriptor_recovery_only and (args.matched_errors or args.manager_boundaries_only
                                          or args.field_boundaries or args.allow_dm_ansi_field_length):
        parser.error('Descriptor recovery runs separately from diagnostic sweeps')
    if args.matched_errors:
        args.manager_boundaries_only = True
    if args.manager_boundaries_only and sys.platform != 'win32':
        parser.error('--manager-boundaries-only requires Windows')
    return args


def audit(args):
    require(C.sizeof(P) == 8, 'Use 64-bit Python')
    windows = sys.platform == 'win32'
    if windows:
        require(args.package and not args.ansi_library, 'Use --package on Windows')
        print('Windows build', sys.getwindowsversion().build)
        dll = C.WinDLL(str(verified_driver(args.package)))
        dm = C.WinDLL('odbc32.dll')
        routes = [('manager-A', dm), ('manager-W', dm)]
        if not args.manager_boundaries_only:
            routes.insert(0, ('direct-W', dll))
    else:
        require(args.library and not args.allow_dm_ansi_field_length, 'Use --library on Linux')
        dll = C.CDLL(str(args.library.resolve()))
        routes = [('direct-W', dll)]
        if args.ansi_library:
            routes.append(('direct-A', C.CDLL(str(args.ansi_library.resolve()))))
    failures, reports = [], []

    def check(label, func, *params):
        print('START', label, flush=True)
        try:
            func(*params)
        except Exception:
            failures.append(label)
            traceback.print_exc()
        else:
            print('PASS', label, flush=True)

    if args.descriptor_recovery_only:
        for version in (3, 380):
            check(f'recovery direct {version}', descriptors, dll, False, version, True)
            if windows:
                check(f'recovery manager {version}', descriptors, dm, True, version, True)
        require(not failures, f'Failed groups: {failures}')
        return 'PASS explicit ARD/APD recovery after SQL error and cancellation'

    for version in VERSIONS:
        for route, lib in routes:
            check(f'diagnostics {route} {version}', diagnostics, lib, route, version, reports,
                  args.field_boundaries or args.manager_boundaries_only, args.matched_errors)
        if version != 2 and not args.manager_boundaries_only:
            check(f'ARD direct {version}', descriptors, dll, False, version)
            if windows:
                check(f'ARD manager {version}', descriptors, dm, True, version)
    print('ANSI FIELD-LENGTH XFAIL', len(reports))
    require(not failures, f'Failed groups: {failures}')
    if reports:
        require(args.allow_dm_ansi_field_length, 'ANSI field length deviations in strict mode')
        print('Known ANSI differences remain. This is not a clean conformance pass.')
    scope = 'manager boundaries' if args.manager_boundaries_only else 'diagnostic retries and ARD restoration'
    return f'PASS {scope}. ANSI field length XFAIL {len(reports)}'


def main():
    args = parse_args()
    logs = ROOT / 'logs'
    logs.mkdir(exist_ok=True)
    path = logs / datetime.now(timezone.utc).strftime('contracts-%Y%m%dT%H%M%S.%fZ.log')
    print('Log', path, flush=True)
    with path.open('x', encoding='utf-8', buffering=1) as log:
        with redirect_stdout(log), redirect_stderr(log):
            try:
                result = audit(args)
            except BaseException:
                traceback.print_exc()
                if args.descriptor_recovery_only:
                    result = 'FAIL explicit ARD/APD recovery'
                elif args.manager_boundaries_only:
                    result = 'FAIL manager boundaries'
                else:
                    result = 'FAIL diagnostic retries and ARD restoration'
            print(result)
    print(result)
    return int(result.startswith('FAIL'))


if __name__ == '__main__':
    sys.exit(main())
