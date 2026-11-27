#!/usr/bin/env python3
"""Install/verify/uninstall additive preview. Python 3.10+, standard library only."""
import argparse,hashlib,json,os,sys
from pathlib import Path
sys.dont_write_bytecode=True
import gm80_safe as gm
HERE=Path(__file__).resolve().parent
RECEIPT='.momo3_zh_receipt.json'
LOCK='.momo3_zh_install.lock'

def digest(b):return hashlib.sha256(b).hexdigest()
def target(root,rel):
 p=Path(rel)
 if p.is_absolute() or '..' in p.parts or ':' in rel or '\\' in rel:raise ValueError('Unsafe relative path')
 out=root/p
 if out.resolve()!=out:raise ValueError('Symlink/junction targets are not supported')
 return out

def splice(src,row):
 if digest(src)!=row['expected_sha256']:raise ValueError('Source fingerprint mismatch')
 out=bytearray();cur=0
 for start,end,texthex in row['splices']:
  if not cur<=start<=end<=len(src):raise ValueError('Invalid source splice')
  out+=src[cur:start]+bytes.fromhex(texthex);cur=end
 out+=src[cur:]
 if digest(out)!=row['output_sha256']:raise ValueError('Patched source fingerprint mismatch')
 return bytes(out)

def make_exe(original,plan):
 m=gm.unpack(original);scripts=m['payload']['sections']['scripts']['slots'];objects=m['payload']['sections']['objects']['slots']
 se={r['index']:splice(scripts[r['index']].source,r) for r in plan['scripts']}
 oe=[]
 for r in plan['objects']:
  src=objects[r['object_id']].actions[r['action_ordinal']]['param_strings'][0]['raw']
  oe.append(dict(object_id=r['object_id'],action_ordinal=r['action_ordinal'],expected_source=src,new_source=splice(src,r)))
 helpers={r['index']:(r['name'],bytes.fromhex(r['source_hex'])) for r in plan['helpers']}
 plain=gm.replace_payload(m,se,oe,helpers);out=gm.pack(original,m,plain)
 if digest(out)!=plan['output_exe_sha256']:raise ValueError('Built EXE fingerprint mismatch')
 return out

def file_records(plan):
 return [{'path':'Momodora3_zh.exe','sha256':plan['output_exe_sha256']}]+[{'path':'data/graphics/misc/'+a['name'],'sha256':a['sha256']} for a in plan['atlases']]

def receipt(root,plan):
 rp=target(root,RECEIPT);r=json.loads(rp.read_text(encoding='utf-8'))
 if r.get('patch_id')!=plan['patch_id'] or r.get('files')!=file_records(plan):raise ValueError('Receipt does not match this patch version')
 for item in r['files']:
  p=target(root,item['path'])
  if not p.is_file() or digest(p.read_bytes())!=item['sha256']:raise ValueError('Installed file missing/changed; nothing removed: '+str(p))
 return r

def run(action,game_dir,bundle_dir=HERE):
 if action not in ('check','install','verify','uninstall'):raise ValueError('Unsupported action')
 root=Path(game_dir).expanduser().resolve(strict=True)
 if not root.is_dir():raise ValueError('Game directory missing')
 bundle_dir=Path(bundle_dir).resolve()
 plan=json.loads((bundle_dir/'patch_plan.json').read_text(encoding='utf-8'))
 original=target(root,'Momodora3.exe').read_bytes()
 if digest(original)!=gm.ORIGINAL_SHA256:raise ValueError('Unsupported original EXE: no files modified')
 if not (root/'data/graphics/misc').is_dir():raise ValueError('Incomplete game folder: data/graphics/misc missing')
 if action=='check':return {'action':'check','status':'supported','game_dir':str(root),'original_sha256':digest(original)}
 if action=='verify':
  receipt(root,plan);return {'action':'verify','status':'verified','game_dir':str(root)}
 lock=target(root,LOCK)
 try:
  with lock.open('xb') as f:f.write(b'Momodora III zh installer lock\n')
 except FileExistsError:raise ValueError('Installer lock exists; do not run concurrently')
 try:
  if action=='uninstall':
   r=receipt(root,plan)
   for item in r['files']:target(root,item['path']).unlink()
   target(root,RECEIPT).unlink()
   return {'action':'uninstall','status':'removed','game_dir':str(root),'original_preserved':True}
  if target(root,RECEIPT).exists():
   receipt(root,plan)
   return {'action':'install','status':'already_installed','game_dir':str(root),'original_preserved':True}
  files=file_records(plan)
  for item in files+[{'path':RECEIPT}]:
   if target(root,item['path']).exists():raise ValueError('Target exists; refusing overwrite: '+item['path'])
  assets={}
  for img in plan['atlases']:
   b=target(bundle_dir,'atlas/'+img['name']).read_bytes()
   if digest(b)!=img['sha256']:raise ValueError('Packaged atlas corrupted')
   assets['data/graphics/misc/'+img['name']]=b
  assets['Momodora3_zh.exe']=make_exe(original,plan)
  written=[];created_dirs=[]
  try:
   for rel,b in assets.items():
    path=target(root,rel);missing=[];parent=path.parent
    while not parent.exists():missing.append(parent);parent=parent.parent
    for d in reversed(missing):d.mkdir();created_dirs.append(d)
    with path.open('xb') as f:
     try:f.write(b)
     except BaseException:
      f.close();path.unlink();raise
    written.append((path,digest(b)))
   rp=target(root,RECEIPT)
   payload=json.dumps({'patch_id':plan['patch_id'],'status':'preview_not_runtime_validated','files':files},indent=2).encode('utf-8')
   with rp.open('xb') as f:
    try:f.write(payload)
    except BaseException:
     f.close();rp.unlink();raise
   written.append((rp,digest(payload)))
   receipt(root,plan)
  except BaseException:
   # Roll back only unchanged files created by this invocation.
   for path,h in reversed(written):
    if path.is_file() and digest(path.read_bytes())==h:path.unlink()
   for d in reversed(created_dirs):
    try:d.rmdir()
    except OSError:pass
   raise
  return {'action':'install','status':'installed','game_dir':str(root),'original_preserved':True,'game_launched':False}
 finally:
  lock.unlink()

def main():
 p=argparse.ArgumentParser(description=__doc__)
 p.add_argument('action',choices=['check','install','verify','uninstall']);p.add_argument('--game-dir',required=True)
 a=p.parse_args();print(json.dumps(run(a.action,a.game_dir),ensure_ascii=True,indent=2))
if __name__=='__main__':
 try:main()
 except Exception as exc:print('STOP:',exc,file=sys.stderr);sys.exit(1)
