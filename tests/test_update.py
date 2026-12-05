import unittest
from vdjautoq.update import newest_release, version_key


def rel(tag, pre=False, draft=False):
    return dict(tag_name=tag, prerelease=pre, draft=draft)


class UpdateTests(unittest.TestCase):
    def test_pep440_and_tag_equivalence(self):
        for package, tag in [('0.9.0a2','v0.9.0-alpha.2'),('0.9.0b1','v0.9.0-beta.1'),('0.9.0rc1','v0.9.0-rc.1')]:
            self.assertEqual(version_key(package),version_key(tag))
        self.assertLess(version_key('0.9.0rc1'),version_key('0.9.0'))

    def test_stable_ignores_preview_drafts_and_invalid(self):
        releases=[rel('v1.1.0-rc.1',True), rel('v1.0.1'), rel('v2.0.0',draft=True), rel('nonsense')]
        self.assertEqual(newest_release(releases,'1.0.0')['tag_name'],'v1.0.1')
        self.assertEqual(newest_release(releases,'1.0.0',True)['tag_name'],'v1.1.0-rc.1')

    def test_no_downgrade_or_repeat(self):
        self.assertIsNone(newest_release([rel('v0.9.0'),rel('v1.0.0')],'1.0.0',True))

    def test_alpha_can_upgrade_to_stable(self):
        self.assertEqual(newest_release([rel('v0.9.0-alpha.2',True),rel('v0.9.0')],'0.9.0a1',True)['tag_name'],'v0.9.0')
