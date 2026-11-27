#!/usr/bin/env python3
"""Compact GM8 GML runtime, with translation lookup data outside code.
No per-string GML branch tree; file contains only ASCII keys/numeric geometry.
"""
from pathlib import Path
TABLE='momo3_zh_table.txt'

def metadata(row):
 fields=[(row['page'],3),(row['x'],4),(row['y'],4),(row['width'],4),(row['height'],4),(row['line_height'],3),(len(row['lines']),3),(row['glyph_count'],4),(int(bool(row.get('dynamic_prefix'))),1)]
 out=''
 for val,width in fields:
  if not 0<=val<10**width:raise ValueError('Metadata field overflow')
  out+=f'{val:0{width}d}'
 for line,adv in zip(row['lines'],row['advances']):
  out+=f'{len(line):03d}'+''.join(f'{x:03d}' for x in adv)
 return out

def write_table(layout,folder):
 lines=['M3ZH1',str(len(layout))]
 for r in layout:
  key=r['source']
  if not key.isascii() or '\r' in key or '\n' in key:raise ValueError('Invalid runtime key')
  lines+=['K'+key+'~',metadata(r)]
 with (folder/TABLE).open('x',encoding='ascii',newline='') as f:f.write('\r\n'.join(lines)+'\r\n')
 return TABLE

def init_source(page_count):
 lines=['''var zfile,zpath,zkey,zdata,zcount,zi,zmagic;
if(variable_global_exists("m3zh_table_ready")) return global.m3zh_table_ready;
global.m3zh_table_ready=0;
global.m3zh_prefix_count=0;
zpath=working_directory+"/data/graphics/misc/momo3_zh_table.txt";
if(!file_exists(zpath)) return false;
zfile=file_text_open_read(zpath);
zmagic=file_text_read_string(zfile);file_text_readln(zfile);
if(zmagic!="M3ZH1") {file_text_close(zfile);return false;}
zcount=real(file_text_read_string(zfile));file_text_readln(zfile);
if(zcount<1 || zcount>4096) {file_text_close(zfile);return false;}
global.m3zh_map=ds_map_create();
for(zi=0;zi<zcount;zi+=1) {
 if(file_text_eof(zfile)) {file_text_close(zfile);ds_map_destroy(global.m3zh_map);return false;}
 zkey=file_text_read_string(zfile);file_text_readln(zfile);
 zdata=file_text_read_string(zfile);file_text_readln(zfile);
 if(string_length(zkey)<3 || string_length(zdata)<30) {file_text_close(zfile);ds_map_destroy(global.m3zh_map);return false;}
 zkey=string_copy(zkey,2,string_length(zkey)-2);
 ds_map_add(global.m3zh_map,zkey,zdata);
 if(string_char_at(zdata,30)="1") {
  global.m3zh_prefix[global.m3zh_prefix_count]=zkey;
  global.m3zh_prefix_count+=1;
 }
}
file_text_close(zfile);
''']
 for page in range(page_count):
  lines.append(f'global.m3zh_bg[{page}]=-1;zpath=working_directory+"/data/graphics/misc/momo3_zh_text_{page}.png";if(file_exists(zpath)) global.m3zh_bg[{page}]=background_add(zpath,true,false);')
 lines.append('global.m3zh_table_ready=1;return true;')
 return '\r\n'.join(lines)

LOOKUP='''var ztext,zi,zkey;
global.m3zh_suffix="";
if(!m3zh_init()) return "";
ztext=string_replace_all(string_replace_all(string(argument0),chr(13),""),chr(10),"#");
if(ds_map_exists(global.m3zh_map,ztext)) return ds_map_find_value(global.m3zh_map,ztext);
for(zi=0;zi<global.m3zh_prefix_count;zi+=1) {
 zkey=global.m3zh_prefix[zi];
 if(string_copy(ztext,1,string_length(zkey))=zkey) {
  global.m3zh_suffix=string_copy(ztext,string_length(zkey)+1,string_length(ztext));
  return ds_map_find_value(global.m3zh_map,zkey);
 }
}
return "";
'''
RENDER='''var zx,zy,zsx,zsy,zc,za,zp,zdata,zbg,zpage,zax,zay,zw,zh,zlh,zlines,zchars,zha,zva,zremain,zli,zpos,zlen,zrw,zn,zsuffix,zoldc;
zdata=m3zh_lookup(argument2);
if(zdata="") return false;
zsuffix=global.m3zh_suffix;
zx=argument0;zy=argument1;zsx=argument3;zsy=argument4;zc=argument5;za=argument6;zp=argument7;
zpage=real(string_copy(zdata,1,3));zax=real(string_copy(zdata,4,4));zay=real(string_copy(zdata,8,4));
zw=real(string_copy(zdata,12,4));zh=real(string_copy(zdata,16,4));zlh=real(string_copy(zdata,20,3));
zlines=real(string_copy(zdata,23,3));zchars=real(string_copy(zdata,26,4));
zbg=global.m3zh_bg[zpage];
if(zbg<0) return false;
zha=fa_left;zva=fa_top;
if(variable_global_exists("m3zh_halign")) zha=global.m3zh_halign;
if(variable_global_exists("m3zh_valign")) zva=global.m3zh_valign;
if(zha=fa_center) zx-=zw*zsx/2;if(zha=fa_right) zx-=zw*zsx;
if(zva=fa_middle) zy-=zh*zsy/2;if(zva=fa_bottom) zy-=zh*zsy;
if(zp<0 || zp>=1) {
 draw_background_part_ext(zbg,zax,zay,zw,zh,zx,zy,zsx,zsy,zc,za);
} else {
 zremain=floor(max(0,zp)*zchars);zpos=31;
 for(zli=0;zli<zlines;zli+=1) {
  zlen=real(string_copy(zdata,zpos,3));zpos+=3;
  zn=min(zlen,max(0,zremain));
  zrw=real(string_copy(zdata,zpos+zn*3,3));
  if(zrw>0) draw_background_part_ext(zbg,zax,zay+zli*zlh,zrw,zlh,zx,zy+zli*zlh*zsy,zsx,zsy,zc,za);
  zpos+=(zlen+1)*3;zremain-=zlen;
 }
}
if(zsuffix!="") {
 zoldc=draw_get_color();draw_set_color(zc);
 draw_set_halign(fa_left);draw_set_valign(fa_top);
 draw_text_transformed(zx+zw*zsx,zy,zsuffix,zsx,zsy,0);
 draw_set_halign(zha);draw_set_valign(zva);draw_set_color(zoldc);
}
return true;
'''
MEASURE='''var zd;
zd=m3zh_lookup(argument0);
if(zd!="") return real(string_copy(zd,16,4));
return string_height_ext(argument0,argument1,argument2);
'''

def compact_helpers(old,page_count):
 result=dict(old)
 result['m3zh_render']=RENDER
 result['m3zh_string_height_ext']=MEASURE
 result['m3zh_init']=init_source(page_count)
 result['m3zh_lookup']=LOOKUP
 return result

def validate_table(path,layout):
 lines=path.read_text(encoding='ascii').splitlines()
 if lines[:2]!=['M3ZH1',str(len(layout))] or len(lines)!=2+2*len(layout):raise AssertionError('Table framing mismatch')
 for i,row in enumerate(layout):
  if lines[2+2*i]!='K'+row['source']+'~':raise AssertionError('Key mismatch')
  d=lines[3+2*i]
  for start,width,key in [(0,3,'page'),(3,4,'x'),(7,4,'y'),(11,4,'width'),(15,4,'height'),(19,3,'line_height'),(25,4,'glyph_count')]:
   if int(d[start:start+width])!=row[key]:raise AssertionError('Metadata mismatch')
  if int(d[22:25])!=len(row['lines']) or int(d[29])!=int(bool(row.get('dynamic_prefix'))):raise AssertionError('Line/prefix mismatch')
  pos=30
  for text,adv in zip(row['lines'],row['advances']):
   n=int(d[pos:pos+3]);pos+=3
   if n!=len(text):raise AssertionError('Glyph count mismatch')
   for j,w in enumerate(adv):
    if int(d[pos+j*3:pos+j*3+3])!=w:raise AssertionError('Reveal mismatch')
   pos+=(n+1)*3
  if pos!=len(d):raise AssertionError('Unconsumed table data')
 return True
