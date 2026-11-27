#!/usr/bin/env python3
"""Self-contained Windows x64 GUI for the unchanged Momodora III 0.3 payload.
No game launch, shell command execution, automatic download or Steam config write.
"""
from __future__ import annotations
import argparse,json,os,queue,sys,threading
from pathlib import Path
sys.dont_write_bytecode=True
import patch_manager as engine
BUNDLE=Path(getattr(sys,'_MEIPASS',Path(__file__).resolve().parent))
APP='莫莫多拉 III 简体中文汉化'
VERSION='0.3.1'
ACTIONS={'check':'检查原版','install':'一键安装汉化','verify':'校验汉化','uninstall':'卸载补丁'}


def steam_options(game_dir):
 p=Path(game_dir).expanduser().resolve(strict=True)
 if not p.is_dir() or '"' in str(p) or '\r' in str(p) or '\n' in str(p):raise ValueError('Invalid game directory')
 engine.run('verify',p,BUNDLE)
 return '"'+str(p/'Momodora3_zh.exe')+'" %command%'


def default_game_dir():
 # Never search drives or touch game files at startup; only check adjacent roots.
 home=Path(sys.executable).resolve().parent if getattr(sys,'frozen',False) else Path(__file__).resolve().parent
 for p in (home,home.parent,Path.cwd()):
  if (p/'Momodora3.exe').is_file() and (p/'data/graphics/misc').is_dir():return str(p)
 return ''


def run_action(action,path):return engine.run(action,path,BUNDLE)


def result_message(action,result):
 if result.get('status')=='already_installed':return '本版本已安装且校验通过，无需重复安装。'
 return {'check':'原版版本校验通过。可以安装0.3汉化预览版。','install':'安装成功！原版和存档未改。请手动启动 Momodora3_zh.exe，或查看 Steam 启动说明。','verify':'汉化文件和回执校验通过。','uninstall':'补丁文件已安全移除。原版和存档保留；若设置过 Steam 启动选项，请清空它。'}[action]


class Patcher:
 def __init__(self,root):
  import tkinter as tk
  from tkinter import ttk
  self.root=root;self.busy=False;self.messages=queue.Queue();self.buttons=[]
  root.title(APP+' · 安装器 '+VERSION);root.geometry('820x610');root.minsize(760,570)
  root.protocol('WM_DELETE_WINDOW',self.close)
  self.path=tk.StringVar(value=default_game_dir());self.status=tk.StringVar(value='选择包含原版 Momodora3.exe 的完整游戏目录。')
  style=ttk.Style();style.theme_use('clam')
  style.configure('TFrame',background='#171923');style.configure('TLabel',background='#171923',foreground='#e6e8f0',font=('Microsoft YaHei UI',10))
  style.configure('Title.TLabel',font=('Microsoft YaHei UI',20,'bold'),foreground='#f7dba7')
  style.configure('Small.TLabel',foreground='#abb2c4',font=('Microsoft YaHei UI',9))
  style.configure('TButton',padding=(10,8),font=('Microsoft YaHei UI',10))
  style.configure('Accent.TButton',background='#e2a862',foreground='#181818')
  frame=ttk.Frame(root,padding=24);frame.pack(fill='both',expand=True)
  ttk.Label(frame,text='Momodora III',style='Title.TLabel').pack(anchor='w')
  ttk.Label(frame,text='简体中文预览 0.3 · 一键安装器 0.3.1 · 无需 Python / 无需联网',style='Small.TLabel').pack(anchor='w',pady=(4,18))
  ttk.Label(frame,text='第一步 · 选择游戏根目录（建议完整测试副本）').pack(anchor='w')
  row=ttk.Frame(frame);row.pack(fill='x',pady=8)
  self.entry=ttk.Entry(row,textvariable=self.path);self.entry.pack(side='left',fill='x',expand=True,ipady=5)
  self.button(row,'浏览…',self.browse).pack(side='left',padx=(8,0))
  ttk.Label(frame,text='仅支持经 SHA-256 校验的 v1.12。目录内需有 Momodora3.exe 和 data/graphics/misc。',style='Small.TLabel').pack(anchor='w')
  actions=ttk.Frame(frame);actions.pack(fill='x',pady=(18,12))
  for action,label in ACTIONS.items():self.button(actions,label,lambda a=action:self.start(a),'Accent.TButton' if action=='install' else 'TButton').pack(side='left',padx=(0,8))
  more=ttk.Frame(frame);more.pack(fill='x',pady=(0,14))
  self.button(more,'打开游戏目录',self.open_folder).pack(side='left',padx=(0,8))
  self.button(more,'Steam 启动说明',self.steam_help).pack(side='left',padx=(0,8))
  self.button(more,'使用说明',lambda:self.show_doc('使用说明','README_zh.md')).pack(side='left',padx=(0,8))
  self.button(more,'运行时许可',self.licenses).pack(side='left')
  self.progress=ttk.Progressbar(frame,mode='indeterminate');self.progress.pack(fill='x',pady=10)
  ttk.Label(frame,textvariable=self.status,wraplength=740).pack(anchor='w',pady=(2,16))
  notes=('安全说明\n'
   '• 原版EXE不覆盖；另存为 Momodora3_zh.exe，只新增图集、映射表和回执。\n'
   '• 不改存档、系统设置或 Steam 配置，安装完成不会自动运行游戏。\n'
   '• 已装的同版本会校验后提示；未知同名文件或被改过的回执会拒绝覆盖/删除。\n'
   '• 在同一游戏目录启动原版和汉化版会共享存档；请提前备份。\n'
   '• 仅短流程验收通过，完整剧情、对白/物品栏版式尚未全程测试。\n'
   '• 非官方、未签名安装器；请核对可信来源与哈希，勿关闭安全软件。')
  ttk.Label(frame,text=notes,style='Small.TLabel',wraplength=740,justify='left').pack(anchor='w')
  root.after(100,self.poll)

 def button(self,parent,label,fn,style='TButton'):
  from tkinter import ttk
  b=ttk.Button(parent,text=label,command=fn,style=style);self.buttons.append(b);return b

 def browse(self):
  from tkinter import filedialog
  p=filedialog.askdirectory(parent=self.root,title='选择包含 Momodora3.exe 的游戏根目录',mustexist=True)
  if p:self.path.set(p)

 def selected(self):
  from tkinter import messagebox
  text=self.path.get().strip().strip('"')
  if not text or not Path(text).is_dir():
   messagebox.showwarning('未选择游戏目录','请选择存在的完整游戏文件夹。',parent=self.root);return None
  return str(Path(text).resolve())

 def set_busy(self,busy):
  self.busy=busy;state='disabled' if busy else 'normal'
  self.entry.configure(state=state)
  for b in self.buttons:b.configure(state=state)
  if busy:self.progress.start(15)
  else:self.progress.stop()

 def start(self,action):
  from tkinter import messagebox
  if self.busy:return
  path=self.selected()
  if path is None:return
  if action=='uninstall' and not messagebox.askyesno('安全卸载','仅移除回执中校验匹配的补丁文件，不删除存档或原版。继续吗？',parent=self.root):return
  self.set_busy(True);self.status.set(ACTIONS[action]+'：正在处理，请稍候…')
  def worker():
   try:self.messages.put(('ok',action,run_action(action,path)))
   except Exception as exc:self.messages.put(('error',action,str(exc)))
  threading.Thread(target=worker,daemon=False).start()

 def poll(self):
  from tkinter import messagebox
  try:
   while True:
    kind,action,result=self.messages.get_nowait();self.set_busy(False)
    if kind=='ok':self.status.set(result_message(action,result))
    else:
     self.status.set('操作已停止，未强制覆盖或删除。')
     messagebox.showerror('无法继续',str(result)+'\n\n请保留错误信息。不要强行替换原版EXE或删除不确定的文件。',parent=self.root)
  except queue.Empty:pass
  self.root.after(100,self.poll)

 def close(self):
  from tkinter import messagebox
  if self.busy:messagebox.showinfo('操作中','请等待当前校验或写入完成后关闭。',parent=self.root)
  else:self.root.destroy()

 def open_folder(self):
  path=self.selected()
  if path:os.startfile(path)

 def show_text(self,title,text):
  import tkinter as tk
  from tkinter import ttk
  w=tk.Toplevel(self.root);w.title(title);w.geometry('810x600');box=tk.Text(w,wrap='word',font=('Microsoft YaHei UI',10),padx=16,pady=14)
  scroll=ttk.Scrollbar(w,command=box.yview);box.configure(yscrollcommand=scroll.set);scroll.pack(side='right',fill='y');box.pack(fill='both',expand=True)
  box.insert('1.0',text);box.configure(state='disabled');return w

 def show_doc(self,title,name):
  p=BUNDLE/name
  self.show_text(title,p.read_text(encoding='utf-8') if p.is_file() else '说明缺失，请下载完整补丁包。')

 def licenses(self):
  text=[]
  for p in sorted((BUNDLE/'Licenses').glob('*')):
   if p.is_file():text.append('\n==== '+p.name+' ====\n'+p.read_text(encoding='utf-8',errors='replace'))
  self.show_text('运行时许可','\n'.join(text))

 def steam_help(self):
  from tkinter import ttk,messagebox
  p=BUNDLE/'Steam启动说明.md';w=self.show_text('通过 Steam 启动中文预览版',p.read_text(encoding='utf-8'))
  def copy_options():
   path=self.selected()
   if not path:return
   try:cmd=steam_options(path)
   except Exception as exc:messagebox.showerror('请先安装并校验汉化',str(exc),parent=w);return
   self.root.clipboard_clear();self.root.clipboard_append(cmd)
   messagebox.showinfo('已复制启动选项','请手动粘贴到原 Steam 条目 → 属性 → 启动选项。\n此方式未在本游戏实测；失败时清空启动选项。\n本工具没有修改 Steam 配置。',parent=w)
  ttk.Button(w,text='复制所选目录的 Steam 启动选项',command=copy_options).pack(side='bottom',pady=8)


def main(argv=None):
 ap=argparse.ArgumentParser(description=__doc__);group=ap.add_mutually_exclusive_group()
 for flag in ['install','remove','check','verify']:group.add_argument('--cli-'+flag,metavar='GAME_DIR')
 ap.add_argument('--report',help='Automation JSON report path (new file only)');ap.add_argument('--ui-self-test',action='store_true',help=argparse.SUPPRESS)
 a=ap.parse_args(argv);action=next((k for k in ('install','remove','check','verify') if getattr(a,'cli_'+k)),None)
 result=None;code=0
 try:
  if action:result=run_action('uninstall' if action=='remove' else action,getattr(a,'cli_'+action))
  else:
   import tkinter as tk
   root=tk.Tk();ui=Patcher(root)
   if a.ui_self_test:
    root.update();result={'status':'gui_constructed','title':root.title(),'buttons':[b.cget('text') for b in ui.buttons],'width':root.winfo_width(),'height':root.winfo_height(),'busy':ui.busy,'frozen':bool(getattr(sys,'frozen',False)),'python':sys.version,'game_launched':False};root.after(1200,root.destroy)
   root.mainloop()
 except Exception as exc:
  result={'status':'error','message':str(exc)};code=1
  if not action and not a.ui_self_test:
   from tkinter import messagebox
   messagebox.showerror('安装器错误',str(exc))
 if result:
  text=json.dumps(result,ensure_ascii=False,indent=2)
  if sys.stdout is not None:print(text)
  if a.report:
   try:
    with Path(a.report).open('x',encoding='utf-8') as f:f.write(text+'\n')
   except Exception:
    code=1
 return code

if __name__=='__main__':sys.exit(main())
