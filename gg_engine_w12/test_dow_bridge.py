"""The ABACUS engine is accepted by its exact folder content, from one pin file."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import dow_bridge  # noqa: E402


def git(root,*args):
    return subprocess.run(['git','-C',str(root),'-c','user.name=t','-c','user.email=t@example.invalid',*args],
                          check=True,text=True,capture_output=True).stdout.strip()


class PinTest(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.engine=self.root/'DMAIC_V3'/'svg_engine'/'pdf_ocg.py'
        self.engine.parent.mkdir(parents=True)
        self.engine.write_text('x=1\n')
        git(self.root,'init','-q')
        git(self.root,'add','-A')
        git(self.root,'commit','-qm','engine')
        tree=git(self.root,'rev-parse','HEAD:DMAIC_V3/svg_engine')
        patch=mock.patch.dict(dow_bridge.PIN,{'tree_sha':tree})
        patch.start()
        self.addCleanup(patch.stop)

    def test_same_engine_in_a_later_commit_is_accepted(self):
        (self.root/'other.txt').write_text('unrelated')
        git(self.root,'add','-A')
        git(self.root,'commit','-qm','merge to main')
        self.assertEqual(dow_bridge.verify_checkout(self.root),self.root.resolve())

    def test_changed_engine_is_refused(self):
        self.engine.write_text('x=2\n')
        with self.assertRaisesRegex(ValueError,'DOW_ENGINE_MODIFIED'):
            dow_bridge.verify_checkout(self.root)
        git(self.root,'commit','-qam','edit')
        with self.assertRaisesRegex(ValueError,'DOW_SHA_DRIFT'):
            dow_bridge.verify_checkout(self.root)

    def test_untracked_file_in_the_engine_is_refused(self):
        (self.engine.parent/'extra.py').write_text('')
        with self.assertRaisesRegex(ValueError,'DOW_ENGINE_MODIFIED'):
            dow_bridge.verify_checkout(self.root)


class CommittedProofTest(unittest.TestCase):
    def test_committed_receipt_names_the_pin(self):
        receipt=json.loads((HERE.parent/'docs/gg_engine/w12/dow_fidelity_receipt.json').read_text(encoding='utf-8'))
        self.assertEqual((receipt['engine_git_sha'],receipt['engine_tree_sha']),
                         (dow_bridge.PIN['head_sha'],dow_bridge.PIN['tree_sha']))

    @unittest.skipUnless(os.environ.get('ABACUS_ROOT'),'needs an ABACUS checkout')
    def test_pinned_commit_holds_the_pinned_engine(self):
        root=Path(os.environ['ABACUS_ROOT'])
        self.assertEqual(git(root,'rev-parse','HEAD'),dow_bridge.PIN['head_sha'])
        dow_bridge.verify_checkout(root)


if __name__=='__main__':
    unittest.main()
