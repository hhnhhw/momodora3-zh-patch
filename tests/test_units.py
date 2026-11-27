#!/usr/bin/env python3
"""Self-contained tests that neither require game bytes nor install anything."""
import json,sys,unittest
from pathlib import Path
R=Path(__file__).resolve().parents[1];sys.path.insert(0,str(R/'tools'))
import atlas_runtime as rt

class TableTests(unittest.TestCase):
 def setUp(self):
  self.layout=[{'source':'Empty','target':'空存档','page':0,'x':4,'y':4,'width':22,'height':13,'line_height':13,'lines':['空存档'],'advances':[[0,11,22,33]],'glyph_count':3},{'source':'#Hello','target':'#你好','page':0,'x':40,'y':4,'width':14,'height':13,'line_height':13,'lines':['','你好'],'advances':[[0],[0,12,24]],'glyph_count':2,'dynamic_prefix':True}]
 def test_metadata_fixed_width_fields(self):
  for row in self.layout:
   encoded=rt.metadata(row)
   self.assertEqual(int(encoded[25:29]),row['glyph_count'])
   self.assertEqual(int(encoded[29]),int(bool(row.get('dynamic_prefix'))))
 def _scratch(self):
  import shutil
  folder=R/'build'/'_unit_scratch'
  shutil.rmtree(folder,ignore_errors=True);folder.mkdir(parents=True,exist_ok=True)
  self.addCleanup(shutil.rmtree,folder,True)
  return folder
 def test_write_table_rejects_nonascii_key(self):
  folder=self._scratch()
  with self.assertRaises(ValueError):
   rt.write_table([{**self.layout[0],'source':'中文键'}],folder)
 def test_write_table_roundtrip(self):
  folder=self._scratch()
  name=rt.write_table(self.layout,folder)
  self.assertTrue(rt.validate_table(folder/name,self.layout))
 def test_build_renderer_source_is_ascii(self):
  for name,source in rt.compact_helpers({'m3zh_draw_text':'legacy'},3).items():self.assertTrue(source.isascii(),name)
 def test_translation_worktables_are_valid(self):
  required={'source','target'}
  for path in (R/'translations').glob('*.json'):
   obj=json.loads(path.read_text(encoding='utf-8'));rows=obj if isinstance(obj,list) else obj['entries']
   self.assertTrue(rows,path)
   for row in rows:
    self.assertIn('source',row,path);self.assertTrue(isinstance(row['source'],str) and row['source'].isascii(),path)
    if 'target' in row:self.assertTrue(row['target'],path)

class PolicyTests(unittest.TestCase):
 def test_readme_points_to_release(self):
  text=(R/'README.md').read_text(encoding='utf-8')
  self.assertIn('/releases/tag/v0.3.1',text)
  self.assertIn('Momodora3ZH_Setup.exe',text)
 def test_private_marker_absent_from_public_text(self):
  # Built by concatenation so this test never embeds a contributor's real path.
  markers=['D:'+chr(92)+'Steam'+'Library','C:'+chr(92)+'Users'+chr(92)]
  for path in R.rglob('*'):
   if path.is_file() and path.suffix in ('.md','.py','.json','.cmd','.ps1','.txt') and 'build' not in path.parts:
    text=path.read_text(encoding='utf-8')
    for marker in markers:self.assertNotIn(marker,text,path)

if __name__=='__main__':unittest.main()
