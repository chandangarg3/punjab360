"""Check the interactive 2022 majority chart in the two shipped editions."""
from decimal import Decimal
from html.parser import HTMLParser
from pathlib import Path
import re
import unittest

DIST = Path(__file__).resolve().parents[1] / 'dist'


class Chart(HTMLParser):
    """Read the seat identifiers, display values and threshold classes."""

    def __init__(self, language):
        super().__init__()
        self.rows = {}
        page = DIST / language / 'opinion-punjab-majority.html'
        self.feed(page.read_text(encoding='utf-8'))
        self.close()

    def handle_starttag(self, tag, attrs):
        if tag != 'a':
            return
        link = dict(attrs)
        marker = link.get('class')
        if marker not in {'under', 'over', 'switch'}:
            return
        seat = re.fullmatch(r'ac-(\d+)\.html', link['href'])
        title = re.fullmatch(r'(.+) · (\d+\.\d{2})% / (\d+\.\d{2})%', link['title'])
        if not seat or not title:
            raise ValueError(f'Invalid chart entry at {self.getpos()}')
        number = int(seat[1])
        if number in self.rows:
            raise ValueError(f'Duplicate constituency {number}')
        if link.get('aria-label') != f"{number} · {link['title']}":
            raise ValueError(f'Accessible label differs for seat {number}')
        self.rows[number] = (marker, Decimal(title[2]), Decimal(title[3]))


class MajorityChart(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.en = Chart('en').rows
        cls.pa = Chart('pa').rows

    def test_matching_constituencies_and_shares(self):
        self.assertEqual(set(self.en), set(range(1, 118)))
        self.assertEqual(self.en, self.pa)

    def test_only_seat_53_crosses_half(self):
        with_nota, without_nota = set(), set()
        for seat, (marker, before, after) in self.en.items():
            with self.subTest(seat=seat):
                self.assertTrue(0 <= before <= after <= 100)
                # A rounded 50.00 cannot establish a strict majority by itself.
                if before != 50:
                    self.assertEqual(marker == 'over', before > 50)
                if after != 50:
                    self.assertEqual(marker != 'under', after > 50)
                if marker == 'over':
                    with_nota.add(seat)
                if marker in {'over', 'switch'}:
                    without_nota.add(seat)
        self.assertEqual((len(with_nota), len(without_nota)), (28, 29))
        self.assertEqual(without_nota - with_nota, {53})

    def test_sas_nagar_denominator(self):
        # Figures in the article. The winner's votes are constant.
        winner, total, nota = 77134, 155196, 1192
        shares = tuple(round(Decimal(winner * 100) / n, 2) for n in (total, total - nota))
        self.assertEqual(self.en[53], ('switch', *shares))


if __name__ == '__main__':
    unittest.main()
