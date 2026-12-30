import unittest
from unittest.mock import patch
from tempfile import TemporaryDirectory
from pathlib import Path
import tkinter as tk
from studio import Studio, inspect_nets, GREEN, GOLD, RED


class Workspace(unittest.TestCase):
    def setUp(self):
        try:
            root = tk.Tk()
        except tk.TclError:
            self.skipTest('Tk display unavailable')
        root.withdraw()
        self.addCleanup(root.destroy)
        with patch.object(Studio,'check_cli'):
            self.ui = Studio(root)
        self.addCleanup(self.ui.pool.shutdown)

    def test_review(self):
        s = self.ui
        s.evidence = [[dict(ref='P1',center=[100,100])]]
        s.refresh('R1')
        self.assertEqual(s.color('P1'),RED)
        self.assertEqual(s.color('R1'),GOLD)
        s.confirm()
        self.assertEqual(s.color('R1'),GREEN)
        s.names['1']='模拟电路'
        with TemporaryDirectory() as folder:
            f = str(Path(folder)/'sample.json')
            with patch('studio.filedialog.asksaveasfilename',return_value=f):
                s.save()
            s.confirm()
            self.assertEqual(s.color('R1'),GOLD)
            with patch('studio.filedialog.askopenfilename',return_value=f):
                s.restore()
        self.assertEqual(s.color('R1'),GREEN)
        self.assertEqual(s.names['1'],'模拟电路')
        self.assertNotIn('P1',s.parts)

    def test_network(self):
        nets = inspect_nets(self.ui.parts)
        self.assertEqual(len(nets),6)
        self.assertTrue(any('R1.1' in n and 'C1.2' in n for n in nets))

    def test_replace_isolated(self):
        from regions import display_evidence
        from replacement import make_entry
        s=self.ui
        src=dict(device='Regulator',center=[100,100],rotation=0,
                 pin_names={'1':'GND'},nets={'1':'GND','2':'VOUT','3':'VIN','4':'VOUT'})
        s.parts={}
        s.evidence=[display_evidence({'parts':{'U7':src}},s.parts)]
        s.refresh('U7')
        code,entry=make_entry(dict(id='C987654321',name='Regulator',pkg='SOT',
             pins=[['4','out'],['3','in'],['1','GND/ADJ'],['2','out']]))
        s.review_candidate(code,entry)
        w=next(c for c in s.r.winfo_children() if isinstance(c,tk.Toplevel))
        next(c for c in w.winfo_children() if isinstance(c,tk.Button) and '应用' in c['text']).invoke()
        self.assertEqual(s.parts['U7']['nets'],['GND','VOUT','VIN','VOUT'])
        self.assertEqual(s.color('U7'),GOLD)
        with TemporaryDirectory() as folder:
            f=str(Path(folder)/'review.json')
            with patch('studio.filedialog.asksaveasfilename',return_value=f):s.save()
            s.parts={}
            with patch('studio.filedialog.askopenfilename',return_value=f):s.restore()
            self.assertEqual(s.parts['U7']['library'],entry)

    def test_missing_and_letter_pins(self):
        from replacement import make_entry,update_part
        code,entry=make_entry(dict(id='C987654322',name='Header',pkg='SMT',
            pins=[['B2','TX'],['A1','RX']]))
        src={'center':[40,50]}
        with self.assertRaises(ValueError):
            update_part({},'J2',src,code,entry,{'A1':'DATA'})
        result=update_part({},'J2',src,code,entry,{'B2':'OUT','A1':'IN'})
        self.assertEqual(result['J2']['nets'],['IN','OUT'])

    def test_module_filter(self):
        s = self.ui
        s.boxes=[(0,0,500,600),(500,0,900,600)]
        s.focus(1)
        self.assertIn('R3',s.refs)
        self.assertNotIn('R1',s.refs)
        s.focus(0)
        self.assertIn('R1',s.refs)
