import unittest
from unittest.mock import patch
from matcher import catalog
from regions import merge, whole


class CliReview(unittest.TestCase):
    def setUp(self):
        code = 'C2977777'
        entry = catalog[code]
        self.device = dict(id=code, name=entry['name'], pkg=entry['package'],
                           pins=list(entry['pins'].items()))
        self.part = dict(device='CH340N', center=[20,30], rotation=0,
                         nets={str(i): f'N{i}' for i in range(1,9)})
        self.row = {'parts': {'U1': self.part}}
        lookup = patch('cli_review.inspect_devices',return_value={code:[self.device]})
        self.live = lookup.start()
        self.addCleanup(lookup.stop)

    def run_merge(self):
        return merge([self.row],lambda msg: None)

    def test_deduplicate_and_resolve_unique_pin(self):
        self.part['nets']['TXD'] = self.part['nets'].pop('6')
        self.row['parts']['U2'] = self.part
        parts,_ = self.run_merge()
        self.assertEqual(parts['U2']['nets'][5],'N6')
        self.assertEqual(len(self.live.call_args.args[0]),1)

    def test_block_package(self):
        self.device['pkg']='Other'
        self.assertFalse(self.run_merge()[0])

    def test_block_pin_change(self):
        self.device['pins'].pop()
        self.assertFalse(self.run_merge()[0])

    def test_whole_image_name_conflict(self):
        self.part['pin_names']={'3':'VCC'}
        with patch('regions.vision',return_value=self.row):
            self.assertFalse(whole(None,lambda msg:None)[0])

    def test_offline(self):
        self.live.side_effect=FileNotFoundError()
        parts,issues=self.run_merge()
        self.assertIn('U1',parts)
        self.assertIn('未完成核验',issues[0])
