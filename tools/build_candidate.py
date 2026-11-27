#!/usr/bin/env python3
"""Offline build only: original inputs read-only, outputs in a fresh research child.
No game process, no installation, no external download, no bytecode recovery.
"""
import argparse,json,re,hashlib,sys
from pathlib import Path
import gm80_safe as gm
import atlas_renderer as ar
R=Path(__file__).resolve().parents[1]

def readjson(name):return json.loads((R/'translations'/name).read_text(encoding='utf-8'))
def source_blobs(meta):
 blobs=[a.source for a in meta['payload']['sections']['scripts']['slots'] if a.present]
 for o in meta['payload']['sections']['objects']['slots']:
  if o.present:
   for a in o.actions:
    blobs.extend(p['raw'] for p in a['param_strings'][:a['param_count']])
 return blobs

def translations(meta,game_dir):
 blobs=source_blobs(meta);entries={};evidence=[];excluded=[]
 terminology={'梦之戒指':'梦境戒指','玛琳的象征':'玛琳的徽记','伊迪娅小雕像':'伊迪娅雕像'}
 def add(row,origin,verified=False):
  s=row['source'];t=row.get('target',row.get('draft_zh_cn',''))
  if not s.isascii():raise ValueError('Non-ASCII key: '+repr(s))
  if not verified and not any(s.encode('ascii') in b for b in blobs):
   excluded.append({'source':s,'origin':origin,'reason':'no exact source bytes; omitted'});return
  if s==t:return
  if s=='Hell':t='冥界'
  for old,new in terminology.items():t=t.replace(old,new)
  kind=row.get('kind','ui');dialog=kind in ('text','textfast','textlarge','question','dialogue')
  e={'source':s,'target':t,'kind':'dialogue' if dialog else kind,'origin':origin}
  if dialog:e.update(width=168,max_height=52)
  if s=='$Uaaah...$':e.update(width=84,max_height=26)
  if kind=='item_desc':e.update(width=156,line_height=12,max_height=72)
  if kind=='item_name':e.update(width=156,line_height=12)
  if origin=='prototype_translations.json':e.update(font_size=11,line_height=12,width=285)
  if s.startswith(('Save time:','Total playtime:','Game completion:')):e.update(font_size=10,line_height=10)
  for k in ('width','dynamic_prefix'): 
   if k in row:e[k]=row[k]
  if s in entries:
   if entries[s]['target']!=t:raise ValueError('Conflicting target '+repr(s))
   return
  entries[s]=e;evidence.append({'source':s,'origin':origin,'verified_source':True})
 for row in readjson('texts_draft.json'):
  file=game_dir/row['file'];b=file.read_bytes();q=int(row['source_offset_hex'],16)
  if b[q:q+len(row['source'])+2]!=b'"'+row['source'].encode('ascii')+b'"':raise ValueError('Room source mismatch')
  add(row,'texts_draft.json',True)
 for name in ['ui_item_translations.json','dialogue_translations.json','prototype_translations.json','supplement_translations.json']:
  for row in readjson(name)['entries']:
   # Dispatched ordinary dialogue only; keep explicitly tagged tests out of build.
   if name=='dialogue_translations.json' and row.get('script_names') and all(n in ('dialog_test','party_txt') for n in row['script_names']):continue
   if row.get('kind')=='item_desc' and '&' in row['source']:
    src=row['source'].split('&');tar=row['target'].split('&')
    if len(src)!=len(tar):raise ValueError('Item page count changed')
    for s,t in zip(src,tar):add({**row,'source':s,'target':t},name)
   else:add(row,name)
 # The game assembles these strings; source components are independently present.
 for key,cn in [('jump','跳跃'),('attack','攻击'),('inventory','物品栏'),('up','上'),('down','下'),('left','左'),('right','右'),('pause','暂停')]:
  if not any(('"'+key+'"').encode() in b for b in blobs):raise ValueError('Input key absent')
  add({'source':'Press button for... '+key,'target':'请按键：'+cn,'kind':'ui','width':138},'generated_input_prompt',True)
 return list(entries.values()),evidence,excluded

def hook_source(src,obj_id=None,event=None):
 new=src
 if obj_id==303 and event==8:
  new=ar.hook_dialog_typewriter(new)
  if new.count(b'if(!m3zh_render(')!=2:raise ValueError('Dialog draw loop anchor mismatch')
 if obj_id==422 and event==8:
  anchor=b'draw_text(xp + 8, yp + 5, dstr)'
  if new.count(anchor)!=3:raise ValueError('Save-menu anchor mismatch')
  new=new.replace(anchor,b'if(!m3zh_render(xp+8,yp+5,menu_text,1,1,draw_get_color(),draw_get_alpha(),dtotal/max(1,string_length(menu_text)))) '+anchor)
 if obj_id==341 and event==8:
  anchor=b'draw_text(view_xview + 8 + 56 + dbox_x, view_yview + dbox_y + 5, dstr)'
  if new.count(anchor)!=1:raise ValueError('Shop draw anchor mismatch')
  new=new.replace(anchor,b'if(!m3zh_render(view_xview+64+dbox_x,view_yview+dbox_y+5,display_string[string_current],1,1,draw_get_color(),draw_get_alpha(),dtotal/max(1,string_length(display_string[string_current])))) '+anchor)
 return ar.hook_draw_calls(new)

def build(output,game_dir,font):
 game_dir=Path(game_dir).expanduser().resolve(strict=True)
 font=Path(font).expanduser().resolve(strict=True)
 if not font.is_file():raise ValueError('A licensed CJK font file is required')
 ar.FONT=font
 if R==game_dir or R in game_dir.parents:raise ValueError('Keep original game outside repository')
 if not re.fullmatch(r'candidate_[a-zA-Z0-9_]+',output):raise ValueError('Output must be candidate_NAME')
 out=R/'build'/output
 if out.exists():raise FileExistsError('Refusing existing output: '+str(out))
 exe=(game_dir/'Momodora3.exe').read_bytes();meta=gm.unpack(exe)
 if gm.pack(exe,meta,meta['plain'])!=exe:raise ValueError('Original no-op failed')
 entries,evidence,excluded=translations(meta,game_dir)
 out.mkdir(parents=True);layout,pages=ar.make_assets(entries,out/'atlas')
 import atlas_runtime as rt
 table=rt.write_table(layout,out/'atlas');rt.validate_table(out/'atlas'/table,layout)
 helpers=rt.compact_helpers(ar.helper_sources([],len(pages)),len(pages))
 scripts=meta['payload']['sections']['scripts']['slots'];objects=meta['payload']['sections']['objects']['slots']
 free=[a.index for a in scripts if not a.present]
 if len(free)<len(helpers):raise ValueError('Insufficient vacant scripts')
 allocations={i:(n,v.encode('ascii')) for i,(n,v) in zip(free,helpers.items())}
 se={};oe=[];changes=[]
 for a in scripts:
  if not a.present:continue
  new=hook_source(a.source)
  if new!=a.source:se[a.index]=new;changes.append({'section':'scripts','index':a.index,'name':a.name.decode('ascii')})
 for o in objects:
  if not o.present:continue
  for ai,act in enumerate(o.actions):
   if not(act['id']==603 and act['action_kind']==7 and act['execution_type']==2 and act['param_count']):continue
   src=act['param_strings'][0]['raw'];new=hook_source(src,o.index,act['event_list'])
   if new!=src:
    oe.append({'object_id':o.index,'action_ordinal':ai,'expected_source':src,'new_source':new})
    changes.append({'section':'objects','index':o.index,'name':o.name.decode('ascii'),'event':act['event_list'],'subevent':act['subevent_id'],'action_ordinal':ai})
 plain=gm.replace_payload(meta,se,oe,allocations);patched=gm.pack(exe,meta,plain)
 with (out/'Momodora3_zh.exe').open('xb') as f:f.write(patched)
 helperdir=out/'helpers';helperdir.mkdir()
 for name,source in helpers.items():
  with (helperdir/(name+'.gml')).open('x',encoding='ascii') as f:f.write(source)
 report={'status':'offline_candidate_not_runtime_validated','input_exe_sha256':gm.sha(exe),'output_exe_sha256':gm.sha(patched),'output_size':len(patched),'translations':len(layout),'atlas_pages':pages,'runtime_table':table,'runtime_helper_bytes':sum(len(v.encode('ascii')) for v in helpers.values()),'helpers':{str(i):n for i,(n,v) in allocations.items()},'changed_script_count':len(se),'changed_object_action_count':len(oe),'changed_object_count':len({e['object_id'] for e in oe}),'changes':changes,'excluded_unmatched_keys':excluded,'unchanged_other_resources':True,'full_decrypt_readback':True,'game_launched':False,'limitations':['English language branch required; original English literals/conditions unchanged.','Target proportional reveal preserves original source timing but dollar-sign shake animation is not reproduced.','Bitmap/image-baked lettering and credits names are not fully translated.','Glyph layout and helper calls have not been tested in this candidate in the game.','No installer yet; do not install by replacing original EXE.']}
 for name,obj in [('build_report.json',report),('translations.json',{'entries':entries,'source_evidence':evidence})]:
  with (out/name).open('x',encoding='utf-8') as f:json.dump(obj,f,ensure_ascii=False,indent=2)
 if (game_dir/'Momodora3.exe').read_bytes()!=exe:raise ValueError('Original changed during build')
 print(json.dumps({k:report[k] for k in ['status','translations','output_size','output_exe_sha256','changed_script_count','changed_object_count','changed_object_action_count','atlas_pages','excluded_unmatched_keys']},ensure_ascii=True,indent=2))
 return out
if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',required=True);p.add_argument('--game-dir',required=True);p.add_argument('--font',required=True,help='Path to a lawfully usable CJK font; no font is bundled');a=p.parse_args();build(a.output,a.game_dir,a.font)
