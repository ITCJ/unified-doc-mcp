import unittest

from unified_doc_mcp.outline import locate_headings, split_texts
from unified_doc_mcp.tracked import tracked_text


class WordTests(unittest.TestCase):
    def test_shift_after_equation_and_table_marker(self):
        actual = {1: '引言', 2: 'x=y', 3: '实验'}
        levels = {1: 1, 3: 2}
        split = split_texts('引言\rx\r=y\r\x07实验\r')
        found = locate_headings(['引言', '  实验'], split, actual.get, levels.get, levels.__contains__)
        self.assertEqual(found, [1, 3])

    def test_no_unconfirmed_heading(self):
        self.assertIsNone(locate_headings(['正文'], ['正文'], lambda i: '正文',
                                          lambda i: 1, lambda i: False))

    def test_overlapping_deletions(self):
        value = '保留删除句尾\r'
        shown, extra = tracked_text(lambda i, j: value[i:j], 0, len(value), [(2, 4), (3, 4)])
        self.assertEqual(shown, '保留句尾\r')
        self.assertEqual(extra, {'deleted_text': '删除'})

    def test_entire_deletion(self):
        shown, extra = tracked_text(lambda i, j: '删除\r'[i:j], 0, 3, [(0, 3)])
        self.assertEqual((shown, extra), ('', {'deleted_text': '删除', 'deleted': True}))


if __name__ == '__main__':
    unittest.main()
