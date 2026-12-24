#!/usr/bin/env python3
"""Offline tests of the Windows and unixODBC ANSI diagnostic policies."""
import contextlib
import ctypes as C
import io
import sys
import unittest
from unittest.mock import Mock

from test_windows_diagnostics import (API, SQL_SUCCESS, SQL_INFO, SQL_ERROR,
                                      SQL_NO_DATA, SQL_DIAG_MESSAGE_TEXT, I, S, report_result)


def fake_api(mode='A', direct=False, message='message'):
    api = API.__new__(API)
    api.mode = mode
    api.direct = direct
    api.unit = 1 if mode == 'A' else 2
    api.label = 'mock'
    api.ansi_field_reports = []
    api.wide_peer = API.__new__(API)
    api.wide_peer.unit = 2
    n = len(message.encode('utf-16-le'))
    api.wide_peer.field = Mock(side_effect=[
        (SQL_SUCCESS, message, n), (SQL_INFO, None, n),
        (SQL_INFO, message[:2], n)])
    return api


class PolicyTests(unittest.TestCase):
    def check(self, api, null_result, short_result, msg='message'):
        with contextlib.redirect_stdout(io.StringIO()):
            api.check_message_field_lengths(
                2, 123, msg, api.strlen(msg), null_result, short_result)

    def test_correct_ansi_lengths_no_deviation(self):
        api = fake_api()
        self.check(api, (SQL_SUCCESS, None, 7), (SQL_INFO, 'me', 7))
        self.assertEqual(api.ansi_field_reports, [])
        api.wide_peer.field.assert_not_called()

    def test_exact_captured_dbc_discrepancy(self):
        msg = 'Invalid CatalogMode: use Auto, Standard or Main'
        self.assertEqual(len(msg), 47)
        api = fake_api(message=msg)
        self.check(api, (SQL_INFO, None, 94), (SQL_INFO, 'In', 94), msg)
        self.assertEqual(len(api.ansi_field_reports), 1)
        self.assertIn("NULL/0=(1, None, 94), short=(1, 'In', 94)",
                      api.ansi_field_reports[0])
        self.assertEqual(api.wide_peer.field.call_count, 3)

    def test_only_one_length_deviates(self):
        for null_len, short_len in ((14, 7), (7, 14)):
            with self.subTest(case=(null_len, short_len)):
                api = fake_api()
                self.check(api, (SQL_INFO, None, null_len),
                           (SQL_INFO, 'me', short_len))
                self.assertEqual(len(api.ansi_field_reports), 1)

    def test_arbitrary_lengths_not_allowed(self):
        for wrong in (0, 8, 13, 15, -999):
            with self.subTest(wrong=wrong):
                for lengths in ((wrong, 7), (7, wrong)):
                    api = fake_api()
                    with self.assertRaises(AssertionError):
                        self.check(api, (SQL_INFO, None, lengths[0]),
                                   (SQL_INFO, 'me', lengths[1]))
                    self.assertEqual(api.ansi_field_reports, [])

    def test_captured_stmt_discrepancies(self):
        # Actual alpha.10 Windows acceptance-diagnostics-ansi.log:
        # HSTMT statement error and truncation warning, in both ODBC 2/3.
        for msg, prefix, ansi_bytes, wide_bytes in (
                ('no such table: missing_ascii (1)', 'no', 32, 64),
                ('data right truncated', 'da', 20, 40)):
            with self.subTest(msg=msg):
                self.assertEqual(len(msg), ansi_bytes)
                api = fake_api(message=msg)
                api.wide_peer.field.side_effect = [
                    (SQL_SUCCESS, msg, wide_bytes),
                    (SQL_SUCCESS, None, wide_bytes),
                    (SQL_INFO, prefix, wide_bytes)]
                self.check(api, (SQL_SUCCESS, None, wide_bytes),
                           (SQL_INFO, prefix, wide_bytes), msg)
                self.assertEqual(len(api.ansi_field_reports), 1)
                self.assertEqual(api.wide_peer.field.call_count, 3)

    def test_double_length_with_success_on_truncation_not_allowed(self):
        api = fake_api()
        with self.assertRaises(AssertionError):
            self.check(api, (SQL_SUCCESS, None, 14), (SQL_SUCCESS, 'me', 14))
        self.assertEqual(api.ansi_field_reports, [])

    def test_null_success_with_arbitrary_length_not_allowed(self):
        for wrong in (0, 13, 15, -999):
            with self.subTest(wrong=wrong):
                api = fake_api()
                with self.assertRaises(AssertionError):
                    self.check(api, (SQL_SUCCESS, None, wrong), (SQL_INFO, 'me', 14))
                self.assertEqual(api.ansi_field_reports, [])

    def test_unicode_length_failure_is_strict(self):
        for direct in (True, False):
            api = fake_api('W', direct)
            self.check(api, (SQL_INFO, None, 14), (SQL_INFO, 'me', 14))
            with self.assertRaises(AssertionError):
                self.check(api, (SQL_INFO, None, 7), (SQL_INFO, 'me', 7))
            self.assertEqual(api.ansi_field_reports, [])

    def test_direct_ansi_length_failure_is_strict(self):
        api = fake_api(direct=True)
        with self.assertRaises(AssertionError):
            self.check(api, (SQL_INFO, None, 14), (SQL_INFO, 'me', 14))

    def test_ansi_error_is_not_a_deviation(self):
        for null_result, short_result in (
                ((SQL_ERROR, None, 14), (SQL_INFO, 'me', 14)),
                ((SQL_INFO, None, 14), (SQL_ERROR, None, 14))):
            api = fake_api()
            with self.assertRaises(AssertionError):
                self.check(api, null_result, short_result)
            self.assertEqual(api.ansi_field_reports, [])

    def test_incorrect_same_handle_w_result_is_not_allowed(self):
        for w_results in (
                [(SQL_SUCCESS, 'wrong', 14), (SQL_INFO, None, 14), (SQL_INFO, 'me', 14)],
                [(SQL_SUCCESS, 'message', 14), (SQL_INFO, None, 7), (SQL_INFO, 'me', 14)],
                [(SQL_SUCCESS, 'message', 14), (SQL_INFO, None, 14), (SQL_INFO, 'me', 7)],
                [(SQL_SUCCESS, 'message', 14), (SQL_INFO, None, 14), (SQL_INFO, 'mx', 14)]):
            api = fake_api()
            api.wide_peer.field.side_effect = w_results
            with self.assertRaisesRegex(AssertionError, 'same-handle W comparison failed'):
                self.check(api, (SQL_INFO, None, 14), (SQL_INFO, 'me', 14))
            self.assertEqual(api.ansi_field_reports, [])

    def test_short_ansi_content_failure_is_not_allowed(self):
        for bad in ('', 'm', 'mx', 'message', None):
            api = fake_api()
            with self.assertRaises(AssertionError):
                self.check(api, (SQL_INFO, None, 14), (SQL_INFO, bad, 14))
            self.assertEqual(api.ansi_field_reports, [])

    def test_nonascii_not_conflated_with_ansi_conversion(self):
        api = fake_api()
        msg = 'сообщение'
        with self.assertRaises(AssertionError):
            self.check(api, (SQL_INFO, None, len(msg)*2),
                       (SQL_INFO, msg[:2], len(msg)*2), msg)

    def test_full_check_record_reaches_remaining_checks_with_captured_lengths(self):
        # Replay the observed A/W length tuples through check_record, not
        # just the classifier. Other successful API results are synthetic;
        # real Windows isolation/clearing still needs the acceptance run.
        for version in (2, 3):
            for typ, msg, state, native, null_rc in (
                    (2, 'Invalid CatalogMode: use Auto, Standard or Main',
                     'S1000' if version == 2 else 'HY000', -1, SQL_INFO),
                    (3, 'no such table: missing_ascii (1)',
                     'S1000' if version == 2 else 'HY000', 1, SQL_SUCCESS),
                    (3, 'data right truncated', '01004', -1, SQL_SUCCESS)):
                with self.subTest(version=version, msg=msg):
                    n = len(msg)
                    api = fake_api(message=msg)
                    full = (SQL_SUCCESS, state, native, msg, n)
                    api.number = Mock(return_value=1)
                    api.rec = Mock(side_effect=[
                        full, (SQL_SUCCESS, state, native, None, n),
                        (SQL_INFO, state, native, '', n),
                        (SQL_INFO, state, native, msg[:4], n),
                        (SQL_NO_DATA, '', 0, None, 0), full])
                    api.field = Mock(side_effect=[
                        (SQL_SUCCESS, msg, n),
                        (null_rc, None, 2*n),
                        (SQL_INFO, msg[:2], 2*n),
                        (SQL_SUCCESS, state, 5)])
                    api.wide_peer.field.side_effect = [
                        (SQL_SUCCESS, msg, 2*n),
                        (null_rc, None, 2*n),
                        (SQL_INFO, msg[:2], 2*n)]
                    def native_field(_typ, _h, _recno, _ident, out, _cap, _size):
                        C.cast(out, C.POINTER(I))[0] = native
                        return SQL_SUCCESS
                    api.diagfield = Mock(side_effect=native_field)
                    with contextlib.redirect_stdout(io.StringIO()):
                        self.assertEqual(api.check_record(typ, 123, msg), full)
                    self.assertEqual(len(api.ansi_field_reports), 1)
                    self.assertEqual(api.field.call_count, 4)
                    self.assertEqual(api.number.call_count, 2)
                    self.assertEqual(api.rec.call_count, 6)
                    api.diagfield.assert_called_once()

    def test_strict_deviation_fails_even_when_groups_pass(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            status = report_result(['pass'], [], ['deviation'], False)
        self.assertTrue(status)
        self.assertIn('CONFORMANCE: FAIL', out.getvalue())

    def test_compatibility_flag_never_waives_group_failure(self):
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertTrue(report_result(['pass'], ['failure'], ['deviation'], True))

    def test_explicit_compatibility_exit_reports_deviation(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            status = report_result(['pass'], [], ['deviation'], True)
        self.assertFalse(status)
        self.assertIn('not a clean standards pass', out.getvalue())
        self.assertIn('1 XFAIL', out.getvalue())

    def test_clean_success(self):
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertFalse(report_result(['pass'], [], [], False))


@unittest.skipUnless(sys.platform == 'linux', 'Linux unixODBC policy')
class UnixAnsiPolicyTests(unittest.TestCase):
    full = (SQL_SUCCESS, '23000', 19, 'message', 7)

    def client(self, *, null=(SQL_SUCCESS, None, 14), short=(SQL_INFO, b'mes', 7)):
        from test_sqlite_errors import UnixAnsiAPI

        api = UnixAnsiAPI.__new__(UnixAnsiAPI)
        api.mode, api.direct, api.label = 'A', False, 'mock'
        api.ansi_field_reports = []
        api.field = Mock(return_value=null)

        def raw(typ, handle, record, ident, out, cap, size):
            self.assertEqual((typ, handle, record, ident, cap), (3, 123, 1, SQL_DIAG_MESSAGE_TEXT, 3))
            rc, data, n = short
            out[:len(data)] = data
            C.cast(size, C.POINTER(S))[0] = n
            return rc

        api.diagfield = raw
        api.rec = Mock(side_effect=[(SQL_INFO, '23000', 19, prefix, 7)
                                    for prefix in ('', 'me', 'mess')] + [self.full])
        api.wide_peer = Mock(mode='W', direct=False)
        api.wide_peer.rec.return_value = self.full
        api.wide_peer.field.side_effect = [(SQL_SUCCESS, None, 14), (SQL_INFO, 'me', 14),
                                           (SQL_SUCCESS, 'message', 14)]
        return api

    def rejected(self, api, typ=3, full=None):
        with self.assertRaises(AssertionError):
            api.check_message_buffers(typ, 123, full or self.full)
        self.assertEqual(api.ansi_field_reports, [])

    def test_exact_pair_and_record_retries(self):
        api = self.client()
        with contextlib.redirect_stdout(io.StringIO()):
            api.check_message_buffers(3, 123, self.full)
        self.assertEqual(len(api.ansi_field_reports), 1)
        self.assertEqual([c.kwargs['cap'] for c in api.rec.call_args_list], [1, 3, 5, 8])
        api.wide_peer.rec.assert_called_once_with(3, 123)
        self.assertEqual([c.kwargs['cap'] for c in api.wide_peer.field.call_args_list], [0, 6, 16])
        for call in api.rec.call_args_list + api.wide_peer.field.call_args_list:
            self.assertEqual(call.args[:2], (3, 123))

    def test_conforming_pair_needs_no_exception(self):
        api = self.client(null=(SQL_SUCCESS, None, 7), short=(SQL_INFO, b'me\0', 7))
        api.check_message_buffers(3, 123, self.full)
        self.assertEqual(api.ansi_field_reports, [])

    def test_partial_or_changed_signature_is_rejected(self):
        for null in ((SQL_SUCCESS, None, 7), (SQL_SUCCESS, None, 13), (SQL_INFO, None, 14)):
            with self.subTest(null=null):
                self.rejected(self.client(null=null))
        for short in ((SQL_INFO, b'me\0', 7), (SQL_INFO, b'mez', 7), (SQL_SUCCESS, b'mes', 7),
                      (SQL_INFO, b'mes', 14), (SQL_INFO, b'mes\0', 7)):
            with self.subTest(short=short):
                self.rejected(self.client(short=short))

    def test_strict_route_still_requires_terminator(self):
        api = self.client()
        api.unit = 1
        with self.assertRaisesRegex(AssertionError, 'A field terminator missing'):
            API.field(api, 3, 123, SQL_DIAG_MESSAGE_TEXT, cap=3)

    def test_scope_is_only_manager_ansi_ascii_statements(self):
        for attr, value in (('direct', True), ('mode', 'W')):
            api = self.client()
            setattr(api, attr, value)
            self.rejected(api)
        self.rejected(self.client(), typ=2)
        self.rejected(self.client(), full=(SQL_SUCCESS, '23000', 19, 'messagé', 7))

    def test_record_or_wide_difference_is_rejected(self):
        for member in ('rec', 'wide_peer.rec', 'wide_peer.field'):
            with self.subTest(member=member):
                api = self.client()
                method = getattr(api.wide_peer if '.' in member else api, member.split('.')[-1])
                method.side_effect = None
                method.return_value = (SQL_ERROR, None, 0)
                self.rejected(api)


if __name__ == '__main__':
    unittest.main(verbosity=2)
