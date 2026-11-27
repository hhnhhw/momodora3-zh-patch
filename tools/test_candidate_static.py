#!/usr/bin/env python3
"""Inspect offline candidate assets/helper source; not a GML runtime emulator."""
import argparse,json,re,sys
from pathlib import Path
from PIL import Image
import gm80_safe as gm
R=Path(__file__).resolve().parents[1]

def main():
 ap=argparse.ArgumentParser();ap.add_argument('--candidate',required=True);ap.add_argument('--game-dir',required=True);args=ap.parse_args()
 name=args.candidate;game_dir=Path(args.game_dir).expanduser().resolve(strict=True)
 if not re.fullmatch('candidate_[a-zA-Z0-9_]+',name):raise ValueError('Bad candidate name')
 folder=R/'build'/name;report=folder/'static_validation.json'
 if report.exists():raise FileExistsError('Preserve existing validation')
 original=(game_dir/'Momodora3.exe').read_bytes();meta=gm.unpack(original)
 exe=(folder/'Momodora3_zh.exe').read_bytes();env=gm.envelope(exe,False);plain=gm.decrypt(exe[env['payload_offset']:],env['table']);data=gm.validate_candidate(meta,plain)
 layout=json.loads((folder/'atlas/layout.json').read_text(encoding='utf-8'))
 tests={'candidate_reparsed_and_fields_validated':True}
 def check(n,v):
  if not v:raise AssertionError(n)
  tests[n]=True
 images=[Image.open(folder/'atlas'/n) for n in layout['pages']]
 check('rgb_black_key_pages',all(i.mode=='RGB' and i.getpixel((0,i.height-1))==(0,0,0) for i in images))
 for row in layout['strings']:
  page=images[row['page']];x,y,w,h=row['x'],row['y'],row['width'],row['height']
  if not(0<x and 0<y and x+w<page.width and y+h<page.height):raise AssertionError('atlas bounds')
  if any('$' in s or '|' in s for s in row['lines']):raise AssertionError('control markers rasterized')
  for line,adv in zip(row['lines'],row['advances']):
   encoded=''.join(f'{v:03d}' for v in adv)
   for count in range(len(line)+1):
    if int(encoded[count*3:count*3+3])!=adv[count]:raise AssertionError('partial reveal width lookup')
 tests['all_atlas_rects_in_bounds']=True;tests['control_markers_not_rasterized']=True;tests['partial_reveal_width_lookup_exact']=True
 helpers=[a for a in data['sections']['scripts']['slots'] if a.present and a.name.startswith(b'm3zh_')]
 table=folder/'atlas/momo3_zh_table.txt'
 check('ascii_helper_scripts',len(helpers)==(12 if table.exists() else 10) and all(a.source.isascii() for a in helpers))
 if table.exists():
  from atlas_runtime import validate_table
  check('external_table_roundtrip_exact',validate_table(table,layout['strings']))
  check('compact_source_under_12KB',sum(len(a.source) for a in helpers)<12000)
  for n in [b'ds_map_create',b'ds_map_add',b'ds_map_exists',b'ds_map_find_value',b'file_text_read_string',b'file_text_readln',b'ds_map_destroy']:
   check('runner_contains_'+n.decode(),n+b'\x00' in original)
 check('no_unsupported_alignment_getters',all(b'draw_get_halign' not in a.source and b'draw_get_valign' not in a.source for a in helpers))
 for n in [b'draw_get_alpha',b'draw_get_color',b'variable_global_exists',b'background_add',b'draw_background_part_ext',b'string_copy',b'real']:
  check('runner_contains_'+n.decode(),n+b'\x00' in original)
 check('original_exe_unchanged',(game_dir/'Momodora3.exe').read_bytes()==original)
 for i in images:i.close()
 output={'status':'passed_static_checks_not_runtime','tests':tests,'exe_sha256':gm.sha(exe),'translation_count':len(layout['strings']),'warning':'No proof of GML compilation, runtime layout, gameplay or performance.'}
 with report.open('x',encoding='utf-8') as f:json.dump(output,f,indent=2)
 print(json.dumps(output,indent=2))
if __name__=='__main__':main()
