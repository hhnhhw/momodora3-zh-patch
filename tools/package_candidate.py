#!/usr/bin/env python3
"""Package only source deltas/new helpers/atlases; never ship the game's EXE/GML."""
import argparse,difflib,json,shutil,re
from pathlib import Path
import gm80_safe as gm
R=Path(__file__).resolve().parents[1]

def delta(a,b):
 changes=[]
 for op,a0,a1,b0,b1 in difflib.SequenceMatcher(None,a,b,autojunk=False).get_opcodes():
  if op!='equal':changes.append([a0,a1,b[b0:b1].hex()])
 return {'expected_sha256':gm.sha(a),'output_sha256':gm.sha(b),'splices':changes}

def main():
 p=argparse.ArgumentParser();p.add_argument('--candidate',required=True);p.add_argument('--output',required=True);p.add_argument('--version',required=True);p.add_argument('--game-dir',required=True);args=p.parse_args()
 game_dir=Path(args.game_dir).expanduser().resolve(strict=True)
 if not re.fullmatch(r'[0-9]+\.[0-9]+(?:\.[0-9]+)?',args.version):raise ValueError('Version must be numeric')
 if any('/' in x or '\\' in x or x in ('.','..') for x in [args.candidate,args.output]):raise ValueError('Names must be direct children')
 cand=R/'build'/args.candidate;out=R/'dist'/args.output
 if out.exists():raise FileExistsError(out)
 exe=(game_dir/'Momodora3.exe').read_bytes();old=gm.unpack(exe)
 patched=(cand/'Momodora3_zh.exe').read_bytes();env=gm.envelope(patched,False);plain=gm.decrypt(patched[env['payload_offset']:],env['table']);new=gm.validate_candidate(old,plain)
 plan={'patch_id':'momodora3-zh-preview-'+args.version,'input_exe_sha256':gm.sha(exe),'output_exe_sha256':gm.sha(patched),'scripts':[],'objects':[],'helpers':[],'atlases':[]}
 for a,b in zip(old['payload']['sections']['scripts']['slots'],new['sections']['scripts']['slots']):
  if a.raw==b.raw:continue
  if not a.present:plan['helpers'].append({'index':b.index,'name':b.name.decode('ascii'),'source_hex':b.source.hex()})
  else:plan['scripts'].append({'index':a.index,**delta(a.source,b.source)})
 for a,b in zip(old['payload']['sections']['objects']['slots'],new['sections']['objects']['slots']):
  if a.raw==b.raw:continue
  for ai,(aa,ba) in enumerate(zip(a.actions,b.actions)):
   for pa,pb in zip(aa['param_strings'],ba['param_strings']):
    if pa['raw']!=pb['raw']:
     if pa['index']!=0:raise ValueError('Expected only Execute-code parameter 0')
     plan['objects'].append({'object_id':a.index,'action_ordinal':ai,**delta(pa['raw'],pb['raw'])})
 assets=sorted((cand/'atlas').glob('momo3_zh_text_*.png'))
 table=cand/'atlas/momo3_zh_table.txt'
 if table.exists():assets.append(table)
 for img in assets:
  plan['atlases'].append({'name':img.name,'sha256':gm.sha(img.read_bytes())})
 out.mkdir(parents=True);(out/'atlas').mkdir();(out/'translations').mkdir()
 shutil.copy2(R/'tools/gm80_safe.py',out/'gm80_safe.py')
 for name in ['patch_manager.py','launcher.py','build_oneclick.ps1','安装汉化.cmd','卸载汉化.cmd']:
  shutil.copy2(R/'installer'/name,out/name)
 shutil.copy2(R/'docs/LOCAL_INSTALLER_GUIDE.md',out/'README_zh.md')
 shutil.copy2(R/'docs/Steam启动说明.md',out/'Steam启动说明.md')
 for item in plan['atlases']:shutil.copy2(cand/'atlas'/item['name'],out/'atlas'/item['name'])
 for name in ['texts_draft.json','ui_item_translations.json','dialogue_translations.json','prototype_translations.json','supplement_translations.json']:
  shutil.copy2(R/'translations'/name,out/'translations'/name)
 for name,obj in [('patch_plan.json',plan),('build_report.json',json.loads((cand/'build_report.json').read_text(encoding='utf-8')))]:
  (out/name).write_text(json.dumps(obj,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
 print('PACKAGED',out,'script deltas',len(plan['scripts']),'object deltas',len(plan['objects']),'helpers',len(plan['helpers']))
 print('No game EXE, DLL, BIN, GMK, saves, audio, original graphics or extracted GML included.')
if __name__=='__main__':main()
