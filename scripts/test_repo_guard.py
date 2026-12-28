import unittest
import subprocess
import sys
from pathlib import Path
from scripts.repo_guard import violations, within, paths, adapter_pair_problems, exception_problems

class GuardTests(unittest.TestCase):
    def test_nested_source(self):
        self.assertEqual(violations(['src/Core/new.cpp'], ['src/Core/new.cpp'], {'src'}, ['src/Core']), [])
    def test_scope_boundary_and_deleted_path(self):
        self.assertFalse(within('src/PhysicsOther/a', 'src/Physics'))
        self.assertEqual(len(violations([], ['src/PhysicsOther/a', 'README.md'], {'src'}, ['src/Physics'])), 2)
    def test_root_control(self):
        self.assertEqual(len(violations(['random-folder/a'], [], {'src'}, [])), 1)
        self.assertFalse(violations(['desktop-ui/src/a'], [], {'src'}, []))
    def test_credentials_and_templates(self):
        self.assertEqual(len(violations(['src/.env', 'src/id_ed25519', 'src/.env.local', 'src/auth.key'], [], {'src'}, [])), 4)
        self.assertFalse(violations(['src/.env.example'], [], {'src'}, []))
    def test_caches_and_spaces(self):
        self.assertEqual(len(violations(['new ui/node_modules/a', 'new ui/test-results/a'], [], {'new ui'}, [])), 2)
        self.assertEqual(paths(b'new ui/a\x00src/b\nfile\x00'), ['new ui/a', 'src/b\nfile'])
    def test_existing_vendor_not_blanket_excluded(self):
        self.assertEqual(len(violations(['codes/example/.venv/a'], [], {'codes'}, [])), 1)
    def test_scope_only_requires_scope(self):
        script = Path(__file__).resolve().with_name('repo_guard.py')
        p = subprocess.run([sys.executable, str(script), '--base', 'HEAD', '--scope-only'], capture_output=True, text=True)
        self.assertEqual(p.returncode, 2)
        self.assertIn('--scope-only requires', p.stderr)
    def test_scope_accepts_exact_file(self):
        self.assertTrue(within('README.md', 'README.md'))
        self.assertFalse(within('README.md.bak', 'README.md'))
    def test_adapter_pairs_identical_pass(self):
        contents = {'CLAUDE.md': b'AGENTS.md pointer', 'GEMINI.md': b'AGENTS.md pointer',
                    '.cursorrules': b'rules', '.windsurfrules': b'rules'}
        self.assertEqual(adapter_pair_problems(contents), [])
    def test_adapter_pairs_diverged_flagged(self):
        contents = {'CLAUDE.md': b'AGENTS.md pointer v1', 'GEMINI.md': b'AGENTS.md pointer v2'}
        problems = adapter_pair_problems(contents)
        self.assertEqual(len(problems), 1)
        self.assertIn('CLAUDE.md', problems[0])
        contents2 = {'.cursorrules': b'a', '.windsurfrules': b'b'}
        self.assertEqual(len(adapter_pair_problems(contents2)), 1)
    def test_report_adapter_pair(self):
        self.assertTrue(adapter_pair_problems({"docs/reports/CLAUDE.md": b"a", "docs/reports/GEMINI.md": b"b"}))

    def test_adapter_pairs_missing_member_not_flagged_here(self):
        # A missing adapter is reported by the ADAPTERS loop, not as divergence.
        self.assertEqual(adapter_pair_problems({'CLAUDE.md': b'x'}), [])
    def test_exception_file_valid_and_comments_only(self):
        self.assertEqual(exception_problems(b'# only comments\n\n'), [])
        self.assertEqual(exception_problems(
            b'docs/manual.pdf  # pinned vendor manual for offline use\n'), [])
    def test_exception_file_bare_path_flagged(self):
        self.assertTrue(exception_problems(b'docs/manual.pdf\n'))
        self.assertTrue(exception_problems(b'docs/manual.pdf  # short\n'))
    def test_exception_file_wildcard_flagged(self):
        self.assertTrue(exception_problems(
            b'*  # exempt everything because it is convenient here\n'))

if __name__ == '__main__':
    unittest.main()
