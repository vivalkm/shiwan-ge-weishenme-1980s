"""Synthetic file-only tests for safe current-reader promotion."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import unittest

import update_verified_reader as u

class PromotionTest(unittest.TestCase):
    def setUp(self):
        stay = TemporaryDirectory()
        self.addCleanup(stay.cleanup)
        self.work = Path(stay.name).resolve(strict=True)
        self.legacy = self.work/'old-unrelated-reader'
        self.legacy.mkdir()
        (self.legacy/'index.html').write_text('legacy')
        self.current = self.work/u.CURRENT
        self.stage = self.work/(u.PREFIX+'test')
        self.stage.mkdir()
        self.new = self.stage/'new'
        self.fixture(self.new,'new')
    def fixture(self, p,text):
        p.mkdir()
        c='a'*40
        (p/'index.html').write_text(text)
        (p/'pack-report.json').write_text(json.dumps({'commit':c}))
        (p/u.MARK).write_text(json.dumps({'version':1,'commit':c,
                              'packReportSha256':u.sha(p/'pack-report.json')}))
    def outcome(self, label):
        self.assertEqual((self.current/'index.html').read_text(),label)
        self.assertEqual((self.legacy/'index.html').read_text(),'legacy')
    def test_first_install(self):
        u.promote(self.work,self.stage,self.current)
        u.cleanup(self.work,self.stage)
        self.outcome('new')
        self.assertFalse(self.stage.exists())
    def test_replaces_in_place_and_no_checkpoint(self):
        self.fixture(self.current,'old')
        u.promote(self.work,self.stage,self.current)
        u.cleanup(self.work,self.stage)
        self.outcome('new')
        self.assertEqual({p.name for p in self.work.iterdir()},
                         {self.current.name,self.legacy.name})
    def test_unmanaged_current_is_not_replaced(self):
        self.current.mkdir()
        (self.current/'index.html').write_text('old')
        with self.assertRaises(ValueError):
            u.promote(self.work,self.stage,self.current)
        self.outcome('old')
    def test_failed_old_rename_keeps_old_current(self):
        self.fixture(self.current,'old')
        def locked(src,dst):
            if src==self.current: raise PermissionError('Windows sharing violation')
            return src.rename(dst)
        with self.assertRaises(PermissionError):
            u.promote(self.work,self.stage,self.current,locked)
        u.cleanup(self.work,self.stage)
        self.outcome('old')
    def test_failed_promote_rolls_back(self):
        self.fixture(self.current,'old')
        def locked(src,dst):
            if src==self.new: raise PermissionError('Windows sharing violation')
            return src.rename(dst)
        with self.assertRaises(PermissionError):
            u.promote(self.work,self.stage,self.current,locked)
        self.assertFalse((self.stage/'previous').exists())
        u.cleanup(self.work,self.stage)
        self.outcome('old')
    def test_failed_rollback_preserves_old_backup_in_scratch(self):
        self.fixture(self.current,'old')
        def locked(src,dst):
            if src in (self.new,self.stage/'previous'): raise PermissionError('locked')
            return src.rename(dst)
        with self.assertRaisesRegex(RuntimeError,'preserved old pack'):
            u.promote(self.work,self.stage,self.current,locked)
        self.assertEqual((self.stage/'previous'/'index.html').read_text(),'old')
    def test_cleanup_cannot_touch_legacy(self):
        with self.assertRaises(ValueError):
            u.cleanup(self.work,self.legacy)
        self.assertTrue(self.legacy.exists())
    def test_lock_exclusive_and_ephemeral(self):
        with u.lock(self.work):
            with self.assertRaises(FileExistsError):
                with u.lock(self.work):
                    self.fail('Second lock unexpectedly succeeded')
            self.assertTrue((self.work/u.LOCK).exists())
        self.assertFalse((self.work/u.LOCK).exists())

if __name__=='__main__':
    unittest.main()
