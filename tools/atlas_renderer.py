#!/usr/bin/env python3
"""Build binary bitmap Chinese text atlases and ASCII-only GM8 draw proxies.

The generated renderer matches original English strings; game strings, numeric
logic, events, saves and Japanese font assets remain unchanged. Unknown text or
missing atlas falls back to original drawing. PNGs use black transparency key
and white binary glyphs for compatibility with the legacy runner.
"""
from __future__ import annotations
import json,math,re
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont

# Set explicitly via build_candidate.py --font. No font or atlas is distributed.
FONT=None
SIZE=12
LINE=13
PAGE=1024
PAD=2


def gml_literal(value:str)->str:
    # GM8 does not support ordinary C-style escapes in quoted GML strings.
    if not value.isascii():raise ValueError('Only exact ASCII source keys may enter GML')
    pieces=[];buf=''
    for c in value:
        if c in '"\\\r\n' or ord(c)<32 or ord(c)>126:
            if buf:pieces.append('"'+buf+'"');buf=''
            pieces.append(f'chr({ord(c)})')
        else:buf+=c
    if buf:pieces.append('"'+buf+'"')
    return '+'.join(pieces) if pieces else '""'


def normalize(value:str)->str:
    return value.replace('\r','').replace('\n','#')


def wrap_target(value:str,font,width:int)->list[str]:
    lines=[]
    for raw in normalize(value).replace('$','').replace('|','').split('#'):
        if raw=='':lines.append('');continue
        cur=''
        for c in raw:
            if cur and font.getlength(cur+c)>width:
                lines.append(cur);cur=c
            else:cur+=c
        lines.append(cur)
    return lines or ['']


def make_assets(entries:list[dict],folder:Path):
    if FONT is None:raise ValueError('Set an explicitly licensed font with --font')
    if folder.exists():raise ValueError('Atlas output exists: '+str(folder))
    folder.mkdir(parents=True)
    font=ImageFont.truetype(str(FONT),SIZE)
    pages=[Image.new('RGB',(PAGE,PAGE),(0,0,0))];page=0;x=PAD;y=PAD;shelf=0;layout=[]
    sources={}
    for entry in entries:
        source=normalize(entry['source']);target=entry['target']
        if not source or not target:continue
        if source in sources:
            if target!=sources[source]:raise ValueError('Conflicting translation: '+repr(source))
            continue
        sources[source]=target
        width=entry.get('width') or (168 if entry.get('kind') in ('dialogue','question','item_desc','item') else 270)
        fs=entry.get('font_size',SIZE);line_height=entry.get('line_height',LINE)
        font=ImageFont.truetype(str(FONT),fs)
        lines=wrap_target(target,font,width)
        if entry.get('max_height') and len(lines)*line_height>entry['max_height']:
            # Reflow translated layout only, never the original key/gameplay text.
            target_layout=normalize(target).lstrip('#').replace('#','')
            lines=wrap_target(target_layout,font,width)
            while len(lines)*line_height>entry['max_height'] and fs>10:
                fs-=1;line_height=fs+1;font=ImageFont.truetype(str(FONT),fs)
                lines=wrap_target(target_layout,font,width)
            if len(lines)*line_height>entry['max_height']:
                raise ValueError('Translation exceeds dialog bounds: '+source)
        advances=[[0]+[int(round(font.getlength(line[:i]))) for i in range(1,len(line)+1)] for line in lines]
        w=max(1,max((max(a) for a in advances),default=1));h=line_height*len(lines)
        if h>PAGE-2*PAD:raise ValueError('Text taller than atlas page: '+source)
        if x+w+PAD>PAGE:x=PAD;y+=shelf+PAD;shelf=0
        if y+h+PAD>PAGE:
            pages.append(Image.new('RGB',(PAGE,PAGE),(0,0,0)));page+=1;x=PAD;y=PAD;shelf=0
        mask=Image.new('L',(w,h),0);d=ImageDraw.Draw(mask)
        for i,line in enumerate(lines):d.text((0,i*line_height),line,font=font,fill=255)
        mask=mask.point(lambda q:255 if q>=100 else 0)
        pages[page].paste((255,255,255),(x,y,x+w,y+h),mask)
        chars=sum(map(len,lines));row={**entry,'source':source,'target':target,'page':page,'x':x,'y':y,'width':w,'height':h,'line_height':line_height,'font_size':fs,'lines':lines,'advances':advances,'glyph_count':chars}
        layout.append(row);x+=w+PAD;shelf=max(shelf,h)
    assets=[]
    for index,image in enumerate(pages):
        name=f'momo3_zh_text_{index}.png';image.save(folder/name,optimize=False);assets.append(name)
    (folder/'layout.json').write_text(json.dumps({'font_size_px':SIZE,'line_height':LINE,'dimensions':[PAGE,PAGE],'black_color_key':True,'pages':assets,'strings':layout},ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    return layout,assets


def renderer(layout:list[dict],page_count:int)->str:
    lines=['// Exact English-key bitmap renderer; no Unicode source sent to GM8.',
      'var zx,zy,zt,zsx,zsy,zc,za,zp,zid,zpage,zax,zay,zw,zh,zn,zrw,zha,zva,zremain,zoldc,zsuffix,zwi,zwidths;',
      'zx=argument0;zy=argument1;zt=string(argument2);zsx=argument3;zsy=argument4;zc=argument5;za=argument6;zp=argument7;',
      'zt=string_replace_all(zt,chr(13),"");zt=string_replace_all(zt,chr(10),"#");',
      'zid=-1;zsuffix="";']
    for index,row in enumerate(layout):
        lines.append(('if' if index==0 else 'else if')+f' (zt={gml_literal(row["source"])}) '+'{'+f'zid={index};zpage={row["page"]};zax={row["x"]};zay={row["y"]};zw={row["width"]};zh={row["height"]};'+'}')
    # Dynamically appended numbers/percent/date strings keep their native byte data.
    dyn=[(i,r) for i,r in enumerate(layout) if r.get('dynamic_prefix')]
    for index,row in dyn:
        src=row['source'];n=len(src)
        lines.append(f'if (zid<0 && string_copy(zt,1,{n})={gml_literal(src)}) '+'{'+f'zid={index};zpage={row["page"]};zax={row["x"]};zay={row["y"]};zw={row["width"]};zh={row["height"]};zsuffix=string_copy(zt,{n+1},string_length(zt));'+'}')
    lines+=['if (zid<0) return false;',
       'if (!variable_global_exists("m3zh_ready")) {global.m3zh_ready=1;']
    for page in range(page_count):
        lines.append(f'global.m3zh_bg{page}=-1;if(file_exists(working_directory+"/data/graphics/misc/momo3_zh_text_{page}.png")) global.m3zh_bg{page}=background_add(working_directory+"/data/graphics/misc/momo3_zh_text_{page}.png",true,false);')
    lines+=['}', 'var zbg;zbg=-1;']
    for page in range(page_count):lines.append(f'if(zpage={page}) zbg=global.m3zh_bg{page};')
    lines+=['if(zbg<0) return false;',
      'zha=fa_left;zva=fa_top;if(variable_global_exists("m3zh_halign")) zha=global.m3zh_halign;if(variable_global_exists("m3zh_valign")) zva=global.m3zh_valign;',
      'if(zha=fa_center) zx-=zw*zsx/2;if(zha=fa_right) zx-=zw*zsx;',
      'if(zva=fa_middle) zy-=zh*zsy/2;if(zva=fa_bottom) zy-=zh*zsy;',
      'if(zp<0 || zp>=1) {draw_background_part_ext(zbg,zax,zay,zw,zh,zx,zy,zsx,zsy,zc,za);} else {']
    for index,row in enumerate(layout):
        lines.append(f'if(zid={index}) '+'{'+f'zremain=floor(max(0,zp)*{row["glyph_count"]});')
        for li,(line,adv) in enumerate(zip(row['lines'],row['advances'])):
            if not line:continue
            # Fixed-width ASCII decimal lookup avoids thousands of GML statements.
            widths=''.join(f'{v:03d}' for v in adv)
            lines.append(f'zwidths="{widths}";zwi=min({len(line)},max(0,floor(zremain)));zrw=real(string_copy(zwidths,zwi*3+1,3));')
            lines.append(f'if(zrw>0) draw_background_part_ext(zbg,zax,zay+{li*row['line_height']},zrw,{row['line_height']},zx,zy+{li*row['line_height']}*zsy,zsx,zsy,zc,za);')
            lines.append(f'zremain-={len(line)};')
        lines.append('}')
    lines+=['}',
      'if(zsuffix!="") {zoldc=draw_get_color();draw_set_color(zc);draw_text_transformed(zx+zw*zsx,zy,zsuffix,zsx,zsy,0);draw_set_color(zoldc);}',
      'return true;']
    return '\r\n'.join(lines)+'\r\n'


def helper_sources(layout:list[dict],page_count:int)->dict[str,str]:
    d={'m3zh_render':renderer(layout,page_count)}
    d['m3zh_draw_set_halign']='global.m3zh_halign=argument0;draw_set_halign(argument0);'
    d['m3zh_draw_set_valign']='global.m3zh_valign=argument0;draw_set_valign(argument0);'
    measure=['var zt;zt=string_replace_all(string_replace_all(string(argument0),chr(13),""),chr(10),"#");']
    for row in layout:
        measure.append(f'if(zt={gml_literal(row["source"])}) return {row["height"]};')
    measure.append('return string_height_ext(argument0,argument1,argument2);')
    d['m3zh_string_height_ext']='\r\n'.join(measure)
    d['m3zh_draw_text']='if(!m3zh_render(argument0,argument1,argument2,1,1,draw_get_color(),draw_get_alpha(),-1)) draw_text(argument0,argument1,argument2);'
    d['m3zh_draw_text_transformed']='if(argument5!=0) {draw_text_transformed(argument0,argument1,argument2,argument3,argument4,argument5);} else if(!m3zh_render(argument0,argument1,argument2,argument3,argument4,draw_get_color(),draw_get_alpha(),-1)) draw_text_transformed(argument0,argument1,argument2,argument3,argument4,argument5);'
    d['m3zh_draw_text_ext']='if(!m3zh_render(argument0,argument1,argument2,1,1,draw_get_color(),draw_get_alpha(),-1)) draw_text_ext(argument0,argument1,argument2,argument3,argument4);'
    d['m3zh_draw_text_color']='if(argument3!=argument4 || argument3!=argument5 || argument3!=argument6) {draw_text_color(argument0,argument1,argument2,argument3,argument4,argument5,argument6,argument7);} else if(!m3zh_render(argument0,argument1,argument2,1,1,argument3,argument7,-1)) draw_text_color(argument0,argument1,argument2,argument3,argument4,argument5,argument6,argument7);'
    d['m3zh_draw_text_ext_color']='if(argument5!=argument6 || argument5!=argument7 || argument5!=argument8) {draw_text_ext_color(argument0,argument1,argument2,argument3,argument4,argument5,argument6,argument7,argument8,argument9);} else if(!m3zh_render(argument0,argument1,argument2,1,1,argument5,argument9,-1)) draw_text_ext_color(argument0,argument1,argument2,argument3,argument4,argument5,argument6,argument7,argument8,argument9);'
    d['m3zh_draw_text_transformed_color']='if(argument5!=0 || argument6!=argument7 || argument6!=argument8 || argument6!=argument9) {draw_text_transformed_color(argument0,argument1,argument2,argument3,argument4,argument5,argument6,argument7,argument8,argument9,argument10);} else if(!m3zh_render(argument0,argument1,argument2,argument3,argument4,argument6,argument10,-1)) draw_text_transformed_color(argument0,argument1,argument2,argument3,argument4,argument5,argument6,argument7,argument8,argument9,argument10);'
    return d


def hook_dialog_typewriter(source: bytes) -> bytes:
    marker=b'for(i = 0; i < string_length(dstr); i += 1) {'
    cursor=0; parts=[]; occurrences=0
    while True:
        start=source.find(marker,cursor)
        if start<0:parts.append(source[cursor:]);break
        # Source has two EN draw loops, no-portrait and portrait. Find closing
        # brace with comments/strings excluded from nesting.
        brace=source.find(b'{',start);depth=1;i=brace+1
        while i<len(source) and depth:
            if source[i:i+2]==b'//':
                j=source.find(b'\n',i+2);i=len(source) if j<0 else j+1;continue
            if source[i:i+2]==b'/*':
                j=source.find(b'*/',i+2);i=len(source) if j<0 else j+2;continue
            if source[i] in (34,39):
                quote=source[i];i+=1
                while i<len(source) and source[i]!=quote:i+=1
                i+=1;continue
            if source[i]==123:depth+=1
            elif source[i]==125:depth-=1
            i+=1
        if depth:raise ValueError('unclosed dialogue loop')
        offset=8 if occurrences==0 else 64
        guard=f'if(!m3zh_render(view_xview+dbox_x+{offset},view_yview+dbox_y+5,dialog_text,dscale,dscale,draw_get_color(),draw_get_alpha(),dtotal/max(1,string_length(dialog_text)))) '.encode('ascii')
        parts.extend([source[cursor:start],guard+b'{\r\n',source[start:i],b'\r\n}'])
        cursor=i;occurrences+=1
    if occurrences not in (0,2):raise ValueError(f'Unexpected dialogue draw-loop count: {occurrences}')
    return b''.join(parts)


def hook_draw_calls(source:bytes)->bytes:
    # lexical scanner skips comments and string literals, including raw CP932 bytes.
    pattern=re.compile(rb'\b(draw_text(?:_transformed_color|_ext_color|_transformed|_color|_ext)?|draw_set_halign|draw_set_valign|string_height_ext)\s*(?=\()')
    result=bytearray();i=0;start=0
    while i<len(source):
        if source[i:i+2]==b'//':
            j=source.find(b'\n',i+2);i=len(source) if j<0 else j+1;continue
        if source[i:i+2]==b'/*':
            j=source.find(b'*/',i+2);i=len(source) if j<0 else j+2;continue
        if source[i] in (34,39):
            quote=source[i];i+=1
            while i<len(source) and source[i]!=quote:i+=1
            i+=1;continue
        m=pattern.match(source,i)
        if m:
            result.extend(source[start:i]);result.extend(b'm3zh_'+m.group(1));i=m.end(1);start=i
        else:i+=1
    result.extend(source[start:]);return bytes(result)
