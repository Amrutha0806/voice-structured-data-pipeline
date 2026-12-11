import unittest,tempfile,os
from pathlib import Path
from unittest.mock import patch
import storage
from extractor import validate_data
class Tests(unittest.TestCase):
    def test_storage(self):
        with tempfile.TemporaryDirectory() as d, patch.dict(os.environ,{'VOICE_LOCAL_STORAGE':'1'}), patch.object(storage,'STORAGE_FILE',Path(d)/'entries.json'):
            a=storage.save_entry('save_note','Note',{'title':'₹ test','content':'hello'},'hello'); b=storage.save_entry('save_note','Note',{'title':'second'},'second'); self.assertNotEqual(a['id'],b['id']); self.assertEqual(len(storage.load_entries()),2); self.assertIn('₹ test',storage.export_csv(storage.load_entries())); storage.delete_entry(a['id']); self.assertEqual(len(storage.load_entries()),1); storage.clear_all(); self.assertEqual(storage.load_entries(),[])
    def test_schema(self):
        validate_data('save_task',{'title':'Call'}); validate_data('save_expense',{'description':'clothes','amount':850,'category':'shopping','payment_method':'UPI'})
        with self.assertRaises(Exception): validate_data('save_expense',{'description':'x','amount':'bad'})
if __name__=='__main__': unittest.main()
