"""Exercise publ.sh offline. Fake commands reject writes and all unknown operations."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[2] / 'publ.sh'


class PublicationSourceTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        (self.root / 'cis-fork').mkdir()
        self.version = self.root / 'cis-fork/VERSION'
        self.version.write_text('1.23.4-rc.2\n')
        self.shim('gh', """case "$*" in
    'attestation verify --help') echo '--source-ref --source-digest --signer-workflow --deny-self-hosted-runners' ;;
    'auth status') ;;
    *) exit 91 ;;
esac""")
        self.shim('git', r"""case "$*" in
    'rev-parse --show-toplevel') pwd ;;
    'diff --quiet'|'diff --cached --quiet'|'fetch origin --tags') ;;
    'rev-parse --verify refs/remotes/origin/development/1.23.4^{commit}') echo head ;;
    'ls-remote --exit-code origin refs/heads/development/1.23.4')
        printf '%s\trefs/heads/development/1.23.4\n' "$TIP" ;;
    'show head:cis-fork/VERSION') echo "$REMOTE_VERSION" ;;
    'show-ref --verify --quiet refs/tags/v1.23.4-rc.2') test -n "$TAG" ;;
    'rev-parse refs/tags/v1.23.4-rc.2^{commit}') echo "$TAG" ;;
    'ls-remote origin refs/tags/v1.23.4-rc.2') ;;
    'merge-base --is-ancestor origin/master head') ;;
    'show-ref --verify --quiet refs/heads/development/1.23.4') exit 1 ;;
    'show refs/tags/v1.0.0:cis-fork/VERSION') echo 1.0.0 ;;
    *) exit 92 ;;
esac""")

    def shim(self, name, body):
        path = self.root / name
        path.write_text('#!/bin/sh\necho "$0 $*" >> calls\n' + body + '\n')
        path.chmod(0o755)

    def invoke(self, *args, **overrides):
        env = dict(PATH=f'{self.root}:/usr/bin:/bin', TIP='head', TAG='', REMOTE_VERSION='1.23.4-rc.2')
        env.update(overrides)
        result = subprocess.run(['bash', SCRIPT, *args], cwd=self.root, env=env, input='NO\n',
                                capture_output=True, text=True)
        calls = (self.root / 'calls').read_text()
        self.assertNotRegex(calls, r'git (push|tag) |gh (workflow|release|api) ')
        return result

    def test_plan_and_remote_use_the_same_series(self):
        plan = self.invoke('--auto', '--plan')
        self.assertEqual(plan.returncode, 0, plan.stderr)
        self.assertIn('origin/development/1.23.4, expected version 1.23.4-rc.2', plan.stdout)
        self.assertNotIn('fetch', (self.root / 'calls').read_text())
        draft = self.invoke('--auto', '--draft')
        self.assertEqual(draft.returncode, 0, draft.stderr)
        self.assertIn('Release: v1.23.4-rc.2 / head', draft.stdout)

    def test_stable_and_explicit_tag(self):
        self.version.write_text('1.23.4\n')
        self.assertIn('stable (--auto), tag v1.23.4', self.invoke('--auto', '--plan').stdout)
        self.assertIn('tag v1.0.0', self.invoke('--plan', 'v1.0.0').stdout)

    def test_disagreement_stops_before_promotion(self):
        for overrides, reason in [({'REMOTE_VERSION': '1.23.4'}, 'Remote VERSION differs'),
                                  ({'TIP': 'moved'}, 'Remote branch changed'),
                                  ({'TAG': 'other'}, 'Tag differs from branch tip')]:
            with self.subTest(reason=reason):
                result = self.invoke('--draft', **overrides)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(reason, result.stderr)

    def test_invalid_local_version_is_offline(self):
        self.version.write_text('1.2.3/other\n')
        self.assertIn('Invalid local VERSION', self.invoke('--draft').stderr)
        self.assertNotIn('fetch', (self.root / 'calls').read_text())


if __name__ == '__main__':
    unittest.main()
