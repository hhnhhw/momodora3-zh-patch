#!/usr/bin/env python3
"""Independent safe batch editor for Momodora III's exact GM8.0 payload.

This source is self-contained and uses no cached bytecode.
All APIs operate in memory; no game files are written. It is locked to the exact
v1.12 original EXE SHA256 and validates every section/record before returning
candidate bytes. Use a separate, verified serializer for object/CodeAction edits.
"""
from __future__ import annotations
import hashlib,struct,zlib
from dataclasses import dataclass
from pathlib import Path
from typing import Any

ORIGINAL_SHA256='92b8d11d3ce224b0339c315337fd47d37dcc42061de86c1855e601cca73b01ba'
ORIGINAL_SIZE=2717585
HEADER_PTR=0x144AC0
EXPECTED_HEADER=0x1E8480
MAX=8*1024*1024
CAP=32*1024*1024
U32=struct.Struct('<I');I32=struct.Struct('<i');U64=struct.Struct('<Q')

class FormatError(ValueError):pass

def sha(b):return hashlib.sha256(b).hexdigest()
def need(b,p,n,label):
 if p<0 or n<0 or p>len(b) or n>len(b)-p:raise FormatError(f'{label} span out of range at {p:#x}')
def u32(b,p,label='u32'):
 need(b,p,4,label);return U32.unpack_from(b,p)[0]
def i32(b,p,label='i32'):
 need(b,p,4,label);return I32.unpack_from(b,p)[0]
def pas(b,p,label,cap=CAP):
 n=u32(b,p,label+' length');
 if n>cap:raise FormatError(label+' too large')
 need(b,p+4,n,label);return b[p+4:p+4+n],p,p+4,p+4+n
def inflate(comp,label,cap=CAP):
 if len(comp)>CAP:raise FormatError(label+' compressed size too large')
 dec=zlib.decompressobj()
 try:
  out=dec.decompress(comp,cap+1)
  if len(out)>cap or dec.unconsumed_tail:raise FormatError(label+' exceeds output cap')
  out+=dec.flush()
 except zlib.error as e:raise FormatError(label+' zlib error '+str(e)) from e
 if len(out)>cap or not dec.eof or dec.unused_data or dec.unconsumed_tail:raise FormatError(label+' invalid zlib boundary')
 return out

def parse_pe(exe):
 if len(exe)<64 or exe[:2]!=b'MZ':raise FormatError('not MZ executable')
 pe=u32(exe,0x3c,'PE e_lfanew');need(exe,pe,24,'PE header')
 if exe[pe:pe+6]!=b'PE\0\0\x4c\x01':raise FormatError('not i386 PE')
 count=struct.unpack_from('<H',exe,pe+6)[0];opt=struct.unpack_from('<H',exe,pe+20)[0];table=pe+24+opt;need(exe,table,count*40,'PE sections')
 sections=[]
 for i in range(count):
  pos=table+i*40;name=exe[pos:pos+8].split(b'\0')[0].decode('ascii','replace');vsize,va,size,off=struct.unpack_from('<IIII',exe,pos+8);need(exe,off,size,'PE raw section');sections.append((name,off,size))
 return {'pe_offset':pe,'sections':sections}

def envelope(exe,original=True):
 if original and (len(exe)!=ORIGINAL_SIZE or sha(exe)!=ORIGINAL_SHA256):raise FormatError('unsupported original Momodora III EXE')
 pe=parse_pe(exe)
 if exe[0xA49BE:0xA49BE+19]!=bytes.fromhex('8B 45 F4 E8 2A BD FD FF 3D 91 D5 12 00 0F 85 18 01 00 00'):raise FormatError('GM8.0 loader mismatch')
 if exe[0xA49E2:0xA49E2+18]!=bytes.fromhex('8B C6 E8 07 BD FD FF 3D 20 03 00 00 0F 85 F5 00 00 00'):raise FormatError('GM8.0 version loader mismatch')
 h=u32(exe,HEADER_PTR,'header pointer')
 if h!=EXPECTED_HEADER or u32(exe,h,'header magic')!=0x12D591 or u32(exe,h+4,'GM version')!=800:raise FormatError('unexpected target header')
 sl=u32(exe,h+16,'settings length');so=h+20;need(exe,so,sl,'settings block');inflate(exe[so:so+sl],'settings')
 dlln,p,_,p=pas(exe,so+sl,'DLL name',4096)
 if dlln!=b'D3DX8.dll':raise FormatError('unexpected DLL envelope')
 dl=u32(exe,p,'DLL compressed length');p+=4;need(exe,p,dl,'DLL block');dll=exe[p:p+dl];inflate(dll,'DLL');p+=dl
 start=p;g1=u32(exe,p,'garbage1 DWORD count');g2=u32(exe,p+4,'garbage2 DWORD count');p+=8
 if g1>1000000 or g2>1000000:raise FormatError('garbage cap exceeded')
 n1=g1*4;need(exe,p,n1,'garbage1');gb1=exe[p:p+n1];p+=n1
 need(exe,p,256,'swap table');table=exe[p:p+256];p+=256
 if len(set(table))!=256:raise FormatError('swap table not permutation')
 n2=g2*4;need(exe,p,n2,'garbage2');gb2=exe[p:p+n2];p+=n2
 len_off=p;plen=u32(exe,p,'encrypted payload length');p+=4
 if not 0<plen<=MAX:raise FormatError('payload size exceeds profile')
 need(exe,p,plen,'ciphertext');suffix=exe[p+plen:]
 if suffix:raise FormatError('target profile has payload suffix')
 return {'pe':pe,'header_offset':h,'settings_length_offset':h+16,'settings':exe[so:so+sl],'dll':dll,'dll_name':dlln,'envelope_start':start,'garbage1_count':g1,'garbage1':gb1,'table':table,'garbage2_count':g2,'garbage2':gb2,'length_offset':len_off,'payload_offset':p,'payload_length':plen,'suffix':suffix,'original_sha256':sha(exe)}

def decrypt(cipher,T):
 R=bytearray(256)
 for i,v in enumerate(T):R[v]=i
 d=bytearray(cipher)
 for j in range(len(d)-1,0,-1):d[j]=(R[d[j]]-d[j-1]-(j&255))&255
 for j in range(len(d)-1,-1,-1):k=max(0,j-T[j&255]);d[j],d[k]=d[k],d[j]
 return bytes(d)
def encrypt(plain,T):
 d=bytearray(plain)
 for j in range(len(d)):
  k=max(0,j-T[j&255]);d[j],d[k]=d[k],d[j]
 for j in range(1,len(d)):d[j]=T[(d[j]+d[j-1]+(j&255))&255]
 return bytes(d)

@dataclass
class Asset:
 index:int
 length_offset:int
 comp_offset:int
 comp:bytes
 raw:bytes
 present:bool
 name:bytes=b''
 source:bytes=b''
 source_len_raw:int=-1
 source_off_raw:int=-1
 source_end_raw:int=-1
 actions:list|None=None

def parse_action(raw,p,obj_index,event_list,subevent,action_index):
 start=p;version=u32(raw,p,'CodeAction version');p+=4
 if version!=440:raise FormatError('CodeAction version mismatch')
 lib,aid,kind,canrel,cond,applies,exec_type=struct.unpack_from('<7I',raw,p);p+=28
 fnname,_,fnnameoff,p=pas(raw,p,'fn name')
 fncode,_,fncodeoff,p=pas(raw,p,'fn code')
 pc=u32(raw,p,'param count');p+=4
 if pc>8 or u32(raw,p,'param type count')!=8:raise FormatError('invalid action parameter table')
 p+=4;types=struct.unpack_from('<8I',raw,p);p+=32
 applies_to=i32(raw,p,'action applies_to');p+=4
 relative=u32(raw,p,'action relative');p+=4
 if relative not in (0,1) or u32(raw,p,'param string count')!=8:raise FormatError('invalid action flags/params')
 p+=4;params=[]
 for pi in range(8):
  val,lo,vo,ve=pas(raw,p,f'param {pi}');params.append({'index':pi,'raw':val,'length_offset_raw':lo,'offset_raw':vo,'end_raw':ve});p=ve
 inv=u32(raw,p,'action invert');p+=4
 return {'object_index':obj_index,'object_id':obj_index,'event_list':event_list,'subevent_id':subevent,'action_index':action_index,'id':aid,'version':version,'action_kind':kind,'execution_type':exec_type,'fn_name':fnname,'fn_code':fncode,'fn_code_len_offset':fncodeoff-4,'fn_code_offset':fncodeoff,'fn_code_end':fncodeoff+len(fncode),'param_count':pc,'param_strings':params,'raw_action_offset':start,'raw_action_end':p},p

def parse_object(asset):
 raw=asset.raw
 if not asset.present:return
 name,_,noff,p=pas(raw,4,'object name',4096);version=u32(raw,p,'object version');p+=4
 if version!=430:raise FormatError('object GM8.0 version mismatch')
 _span=struct.unpack_from('<iIIIIii',raw,p);p+=28
 ec=u32(raw,p,'object event list count');p+=4
 if ec!=11:raise FormatError('object event list count mismatch')
 actions=[]
 for evlist in range(ec+1):
  while True:
   sub=i32(raw,p,'subevent ID');p+=4
   if sub<0:break
   evver=u32(raw,p,'event version');ac=u32(raw,p+4,'action count');p+=8
   if evver!=400 or ac>100000:raise FormatError('bad object event block')
   for ai in range(ac):act,p=parse_action(raw,p,asset.index,evlist,sub,ai);actions.append(act)
 if p!=len(raw):raise FormatError('object raw tail')
 asset.name=name;asset.actions=actions

def parse_assets(b,p,name,parse=False):
 st=p;ver=u32(b,p,name+' version');count=u32(b,p+4,name+' count');p+=8
 if ver!=800 or count>100000:raise FormatError(f'bad {name} section')
 rows=[]
 for i in range(count):
  lo=p;sz=u32(b,p,name+' slot size');p+=4
  if sz>MAX:raise FormatError('asset record cap')
  co=p;need(b,p,sz,name+' compressed record');comp=b[p:p+sz];p+=sz;raw=inflate(comp,name+' record')
  present=u32(raw,0,name+' present')
  if present not in (0,1) or (present==0 and raw!=b'\0\0\0\0'):raise FormatError('invalid asset present')
  a=Asset(i,lo,co,comp,raw,bool(present))
  if present and parse and name=='scripts':
   nm,_,no,p0=pas(raw,4,'script name',4096);sv=u32(raw,p0,'script version');p0+=4
   if sv!=800:raise FormatError('script version mismatch')
   src,slo,so,se=pas(raw,p0,'script source')
   if se!=len(raw):raise FormatError('script raw trailing')
   a.name=nm;a.source=src;a.source_len_raw=slo;a.source_off_raw=so;a.source_end_raw=se
  if present and parse and name=='objects':parse_object(a)
  rows.append(a)
 return {'name':name,'version':ver,'count':count,'start':st,'end':p,'raw':b[st:p],'slots':rows},p

def parse_payload(plain):
 junk=u32(plain,0,'inner junk');p=4+junk*4;pro=u32(plain,p,'pro');gameid=u32(plain,p+4,'game id');guid=plain[p+8:p+24];p+=24
 if pro not in (0,1):raise FormatError('invalid pro')
 ext=(u32(plain,p,'ext ver'),u32(plain,p+4,'ext count'))
 if ext!=(700,0):raise FormatError('extension profile changed')
 sections={'extensions':{'start':p,'end':p+8,'raw':plain[p:p+8]}};p+=8
 for n in ('triggers',):sections[n],p=parse_assets(plain,p,n)
 cv=u32(plain,p,'constant version');cc=u32(plain,p+4,'constant count');cstart=p;p+=8;const=[]
 for i in range(cc):
  n,_,no,p=pas(plain,p,'const name');e,_,eo,p=pas(plain,p,'const expr');const.append((n,e))
 sections['constants']={'start':cstart,'end':p,'raw':plain[cstart:p],'rows':const}
 for n in ('sounds','sprites','backgrounds','paths','scripts','fonts','timelines','objects','rooms'):
  sections[n],p=parse_assets(plain,p,n,parse=n in ('scripts','objects'))
 ids=p;inst=i32(plain,p,'last instance');tile=i32(plain,p+4,'last tile');p+=8
 incstart=p;iv=u32(plain,p,'included version');ic=u32(plain,p+4,'included count');p+=8
 if iv!=800 or ic>100000:raise FormatError('included section mismatch')
 for _ in range(ic):n=u32(plain,p,'include size');p+=4;p+=n
 sections['after_assets']={'start':ids,'end':len(plain),'raw':plain[ids:]}
 return {'plain':plain,'pro':pro,'game_id':gameid,'guid':guid,'ids':(inst,tile),'sections':sections}

def unpack(exe):
 env=envelope(exe,original=True);plain=decrypt(exe[env['payload_offset']:env['payload_offset']+env['payload_length']],env['table']);payload=parse_payload(plain)
 return {'exe':exe,'env':env,'plain':plain,'payload':payload}

def replace_payload(meta,script_edits,object_edits,helpers=None):
 """Edit only selected GML fields; vacant-slot helpers are (ASCII name,source).
 Object edits specify action_ordinal and param_index, avoiding duplicate event IDs.
 Multiple source edits in the same raw record are applied in original-offset order.
 """
 p=meta['plain'];ss=meta['payload']['sections']['scripts'];os=meta['payload']['sections']['objects'];srep={};orep={}
 helpers=helpers or {}
 def field(v):
  if not isinstance(v,bytes) or len(v)>CAP:raise FormatError('source must be bounded bytes')
  return U32.pack(len(v))+v
 for idx,newsrc in script_edits.items():
  if type(idx)!=int or not 0<=idx<len(ss['slots']):raise FormatError('script index out of bounds')
  a=ss['slots'][idx]
  if not a.present:raise FormatError('cannot replace absent script')
  if newsrc!=a.source:srep[idx]=a.raw[:a.source_len_raw]+field(newsrc)
 existing={a.name for a in ss['slots'] if a.present}
 for idx,(name,source) in helpers.items():
  if type(idx)!=int or not 0<=idx<len(ss['slots']):raise FormatError('helper index out of bounds')
  a=ss['slots'][idx]
  if a.present or idx in script_edits or a.raw!=b'\0\0\0\0':raise FormatError('helper slot not vacant')
  if not name.isascii() or not name.isidentifier():raise FormatError('invalid helper name')
  nb=name.encode('ascii')
  if nb in existing:raise FormatError('duplicate helper name')
  existing.add(nb)
  if not source.isascii():raise FormatError('helper source must be ASCII')
  srep[idx]=U32.pack(1)+field(nb)+U32.pack(800)+field(source)
 grouped={}
 for edit in object_edits:
  oi=edit['object_id'];ai=edit['action_ordinal'];pi=edit.get('param_index',0)
  if type(oi)!=int or not 0<=oi<len(os['slots']):raise FormatError('object index out of bounds')
  obj=os['slots'][oi]
  if not obj.present or not 0<=ai<len(obj.actions):raise FormatError('invalid action ordinal')
  act=obj.actions[ai]
  if not (act['id']==603 and act['action_kind']==7 and act['execution_type']==2 and 0<=pi<act['param_count']):raise FormatError('not an execute-code action source')
  par=act['param_strings'][pi]
  if par['raw']!=edit['expected_source']:raise FormatError('object GML compare-before-write failed')
  if edit['new_source']==par['raw']:continue
  grouped.setdefault(oi,[]).append((par['length_offset_raw'],par['end_raw'],field(edit['new_source'])))
 for oi,edits in grouped.items():
  obj=os['slots'][oi];out=bytearray();cursor=0
  for lo,end,val in sorted(edits):
   if not cursor<=lo<end<=len(obj.raw):raise FormatError('overlapping/out-of-range object edits')
   out+=obj.raw[cursor:lo]+val;cursor=end
  out+=obj.raw[cursor:];orep[oi]=bytes(out)
 def secbytes(sec,repl):
  out=bytearray(struct.pack('<II',sec['version'],sec['count']))
  for a in sec['slots']:
   comp=a.comp if a.index not in repl else zlib.compress(repl[a.index],6)
   out+=U32.pack(len(comp))+comp
  return bytes(out)
 snew=secbytes(ss,srep);onew=secbytes(os,orep)
 plain=p[:ss['start']]+snew+p[ss['end']:os['start']]+onew+p[os['end']:]
 if len(plain)>MAX:raise FormatError('edited payload too large')
 cand=parse_payload(plain)
 if p[:ss['start']]!=plain[:ss['start']]:raise FormatError('payload prefix changed')
 for n,sec in meta['payload']['sections'].items():
  if n not in ('scripts','objects') and cand['sections'][n]['raw']!=sec['raw']:raise FormatError('unexpected outside-section change '+n)
 for n,repl in [('scripts',srep),('objects',orep)]:
  old=meta['payload']['sections'][n];new=cand['sections'][n]
  if old['count']!=new['count']:raise FormatError('slot count changed')
  for a,b in zip(old['slots'],new['slots']):
   if b.raw!=repl.get(a.index,a.raw):raise FormatError(n+' raw record mismatch')
   if a.index not in repl and b.comp!=a.comp:raise FormatError(n+' unchanged compressed record changed')
 return plain

def validate_candidate(meta,plain):
 old=meta['payload'];new=parse_payload(plain)
 ss=old['sections']['scripts']
 if plain[:ss['start']]!=meta['plain'][:ss['start']]:raise FormatError('payload prefix changed')
 for n,sec in old['sections'].items():
  ns=new['sections'][n]
  if n not in ('scripts','objects'):
   if ns['raw']!=sec['raw']:raise FormatError('unauthorized section change: '+n)
   continue
  if sec['count']!=ns['count']:raise FormatError('resource slot count changed')
  for a,b in zip(sec['slots'],ns['slots']):
   if a.raw==b.raw:
    if a.comp!=b.comp:raise FormatError('unchanged compressed record changed')
    continue
   if n=='scripts':
    if not b.present:raise FormatError('script deleted')
    if a.present:
     expected=a.raw[:a.source_len_raw]+U32.pack(len(b.source))+b.source
    else:
     if not b.name.startswith(b'm3zh_') or not b.name.isascii() or not b.source.isascii():raise FormatError('invalid helper allocation')
     expected=U32.pack(1)+U32.pack(len(b.name))+b.name+U32.pack(800)+U32.pack(len(b.source))+b.source
    if b.raw!=expected:raise FormatError('script metadata changed')
   else:
    if not a.present or not b.present or len(a.actions)!=len(b.actions):raise FormatError('object structure changed')
    changes=[]
    for aa,ba in zip(a.actions,b.actions):
     if len(aa['param_strings'])!=len(ba['param_strings']):raise FormatError('action parameter count changed')
     for pa,pb in zip(aa['param_strings'],ba['param_strings']):
      if pa['raw']==pb['raw']:continue
      if aa['id']!=603 or aa['action_kind']!=7 or aa['execution_type']!=2 or pa['index']>=aa['param_count']:raise FormatError('non-code parameter changed')
      changes.append((pa['length_offset_raw'],pa['end_raw'],U32.pack(len(pb['raw']))+pb['raw']))
    expected=bytearray();cursor=0
    for lo,end,value in sorted(changes):expected+=a.raw[cursor:lo]+value;cursor=end
    expected+=a.raw[cursor:]
    if bytes(expected)!=b.raw:raise FormatError('object bytes outside allowed source fields changed')
 names=[a.name for a in new['sections']['scripts']['slots'] if a.present]
 if len(names)!=len(set(names)):raise FormatError('duplicate script names')
 return new

def pack(exe,meta,plain):
 if hashlib.sha256(exe).hexdigest()!=ORIGINAL_SHA256:raise FormatError('wrong base EXE')
 if meta['exe']!=exe:raise FormatError('wrong metadata base')
 if not isinstance(plain,bytes) or len(plain)>MAX:raise FormatError('invalid candidate payload')
 candidate=validate_candidate(meta,plain)
 enc=encrypt(plain,meta['env']['table']);env=meta['env'];out=exe[:env['length_offset']]+U32.pack(len(enc))+enc
 if out[:env['length_offset']]!=exe[:env['length_offset']]:raise FormatError('EXE prefix mismatch')
 rd=envelope(out,original=False);back=decrypt(out[rd['payload_offset']:rd['payload_offset']+rd['payload_length']],rd['table'])
 if back!=plain:raise FormatError('repack readback mismatch')
 return out

def main():
 src=Path('Momodora3.exe').read_bytes();meta=unpack(src);rebuilt=pack(src,meta,meta['plain']);assert rebuilt==src
 print('rooms',len(meta['payload']['sections']['rooms']['slots']),'scripts',len(meta['payload']['sections']['scripts']['slots']),'objects',len(meta['payload']['sections']['objects']['slots']),'no-op-exact',rebuilt==src)
 for name in ('txt_pass2','txt_pass','ct_sparkle','dialogbox','save_menu','char_select_ob','pause_ob'):
  a=next(x for x in meta['payload']['sections']['objects']['slots'] if x.present and x.name==name.encode('ascii'))
  print('object',a.index,name,'actions',len(a.actions))

if __name__=='__main__':main()
