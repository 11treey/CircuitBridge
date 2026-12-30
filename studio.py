def _select_runtime():
    """Recover when VS Code launches the Windows script with a bare Python."""
    import importlib.util
    import subprocess
    import sys
    from pathlib import Path

    if sys.platform != 'win32' or sys.prefix != sys.base_prefix:
        return
    required = ('PIL', 'numpy', 'tkinter')
    if all(importlib.util.find_spec(name) for name in required):
        return
    if sys.version_info[:2] == (3, 14):
        return
    candidate = Path.home() / 'AppData/Local/Programs/Python/Python314/python.exe'
    if not candidate.is_file():
        return
    check = subprocess.run([str(candidate), '-B', '-c', 'import PIL.ImageTk, numpy, tkinter'])
    if check.returncode == 0:
        print('Studio 当前解释器缺少依赖，已切换至 Python 3.14。', flush=True)
        raise SystemExit(subprocess.call([str(candidate), '-B', '-X', 'utf8',
                                         str(Path(__file__).resolve()), *sys.argv[1:]]))


if __name__ == '__main__':
    _select_runtime()

import tkinter as tk
from tkinter import ttk,filedialog,messagebox
from PIL import ImageTk
from engine import *
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from reconstruct import build
from regions import regions,analyze,whole


from collections import defaultdict
from tkinter.scrolledtext import ScrolledText
from tkinter import simpledialog
from jlc_live import _run,search
from replacement import candidate,definition,old_mapping,update_part

INK='#142b42'
MUTED='#597186'
TEAL='#007e74'
PALE='#e2f5f1'
BG='#edf2f6'
WHITE='#ffffff'
GREEN='#05855c'
GOLD='#bd7800'
RED='#d43f4b'
FONT='Microsoft YaHei UI'


def label(parent,text='',size=10,color=INK,bold=False,**kw):
    return tk.Label(parent,text=text,bg=parent['bg'],fg=color,
                    font=(FONT,size,'bold' if bold else 'normal'),anchor='w',**kw)


def button(parent,text,cmd,bg=WHITE,fg=INK):
    return tk.Button(parent,text=text,command=cmd,bg=bg,fg=fg,relief='flat',
                     activebackground=PALE,activeforeground=TEAL,bd=0,cursor='hand2',
                     padx=12,pady=7,font=(FONT,10,'bold'))


def module_name(items):
    names=' '.join(definition(x).get('name',x['device']) for x in items.values()).upper()
    nets={n for x in items.values() for n in x['nets']}
    for needle,title in [('ESP32','ESP32 主控'),('TYPE-C','Type-C 接口'),('AMS1117','稳压电源'),
                         ('TF-','TF 卡'),('CH340','串口通信'),('GT-TC','复位与下载')]:
        if needle in names:return title
    if any(n.startswith('LCD_') for n in nets):return 'LCD 接口'
    if items and all(re.fullmatch('[RC][0-9]+',k) for k in items):return '阻容网络'
    return ''


def inspect_nets(parts):
    validate(parts)
    endpoints=defaultdict(list)
    for ref,o in parts.items():
        pins=definition(o).get('pins') or range(1,len(o['nets'])+1)
        for pin,net in zip(pins,o['nets']):
            endpoints[net].append(f'{ref}.{pin}')
    return [f'{n}    '+('未连接占位' if n.startswith('NC_') else '单端，请核对' if len(v)==1 else f'{len(v)} 端')
            +'    '+', '.join(v) for n,v in sorted(endpoints.items(),key=lambda kv:len(kv[1]))]


class Studio:
    def __init__(self,r):
        self.r=r
        r.title('CircuitBridge AI   /   原理图重建工作室')
        r.geometry(f'{min(1480,r.winfo_screenwidth()-40)}x{min(910,r.winfo_screenheight()-90)}')
        r.minsize(980,640)
        r.configure(bg=BG)
        self.pool=ThreadPoolExecutor(2)
        self.busy=False
        self.status=tk.StringVar()
        self.progress=''
        self.make_ui()
        self.load(Path(__file__).with_name('network.png'))
        try:
            self.parts=local(self.im,'RC')
            self.refresh()
            self.status.set('本地阻容示例已载入，可点击器件查看引脚，或上传自己的原理图。')
        except Exception:
            self.status.set('请上传原理图，或使用工具菜单识别示例。')
        self.check_cli()

    def make_ui(self):
        r=self.r
        top=tk.Frame(r,bg=INK)
        top.pack(fill='x')
        label(top,'CircuitBridge',17,WHITE,True).pack(side='left',padx=(20,2),pady=10)
        label(top,'AI',17,'#57e3c6',True).pack(side='left')
        label(top,' /   原理图重建工作室',10,'#c3d6e7').pack(side='left',padx=12)
        self.cli=button(top,'●  正在检测 CLI',self.check_cli,INK,'#abc2d7')
        self.cli.pack(side='right',padx=14)
        nav=tk.Frame(r,bg=WHITE)
        nav.pack(fill='x')
        for title,cmd in [('上传图片',self.pick),('智能识别',self.segment),('器件匹配',self.lookup_selected),
                          ('网络检查',self.network),('生成工程',self.generate)]:
            b=button(nav,title,cmd,TEAL if title=='智能识别' else WHITE,WHITE if title=='智能识别' else INK)
            b.pack(side='left',padx=6,pady=7)
        menu=tk.Menubutton(nav,text='更多工具  ▾',bg=WHITE,fg=MUTED,font=(FONT,10),cursor='hand2')
        m=tk.Menu(menu,tearoff=False,font=(FONT,10))
        menu.configure(menu=m)
        for title,mode in [('整图模型识别','AI'),('阻容走线','RC'),('555 识别','OCR'),('引脚表','Pins')]:
            m.add_command(label=title,command=lambda v=mode:self.run(v))
        m.add_separator()
        m.add_command(label='导入复核 JSON',command=self.restore)
        m.add_command(label='保存复核 JSON',command=self.save)
        menu.pack(side='right',padx=15)
        button(nav,'复核详情',self.details,WHITE,TEAL).pack(side='right')
        footer=tk.Frame(r,bg=WHITE)
        footer.pack(side='bottom',fill='x')
        label(footer,'任务进度',10,INK,True).pack(side='left',padx=16,pady=10)
        style=ttk.Style()
        style.theme_use('clam')
        style.configure('CB.Horizontal.TProgressbar',background=TEAL,troughcolor=BG,
                        borderwidth=0,lightcolor=TEAL,darkcolor=TEAL,thickness=8)
        self.meter=ttk.Progressbar(footer,length=160,style='CB.Horizontal.TProgressbar')
        self.meter.pack(side='left')
        self.percent=label(footer,'0%',10,TEAL,True,width=6)
        self.percent.pack(side='left',padx=10)
        label(footer,textvariable=self.status,color=MUTED).pack(side='left',fill='x',expand=True)
        body=tk.Frame(r,bg=BG)
        body.pack(fill='both',expand=True,padx=12,pady=12)
        left=tk.Frame(body,bg=WHITE,width=184)
        left.pack(side='left',fill='y')
        left.pack_propagate(False)
        title=tk.Frame(left,bg=WHITE)
        title.pack(fill='x',padx=10,pady=(9,4))
        label(title,'功能模块',12,INK,True).pack(side='left')
        button(title,'改名',self.rename,WHITE,TEAL).pack(side='right')
        self.modules=self.listbox(left,9,self.switch)
        label(left,'器件列表',11,INK,True).pack(anchor='w',padx=14,pady=(12,6))
        self.list=self.listbox(left,3,self.select,True)
        right=tk.Frame(body,bg=WHITE,width=306)
        right.pack(side='right',fill='y')
        right.pack_propagate(False)
        label(right,'器件详细信息',12,INK,True).pack(anchor='w',padx=15,pady=(14,6))
        self.info=label(right,justify='left',wraplength=278)
        self.info.pack(fill='x',padx=15)
        actions=tk.Frame(right,bg=WHITE)
        actions.pack(side='bottom',fill='x',padx=12,pady=12)
        button(actions,'应用纠错',self.apply,BG).pack(side='left',expand=True,fill='x',padx=3)
        self.confirm_btn=button(actions,'确认器件',self.confirm,TEAL,WHITE)
        self.confirm_btn.pack(side='left',expand=True,fill='x',padx=3)
        label(right,'官方库候选器件',10,INK,True).pack(anchor='w',padx=15,pady=(12,4))
        row=tk.Frame(right,bg=WHITE)
        row.pack(fill='x',padx=12)
        self.query=ttk.Entry(row,width=12)
        self.query.pack(side='left',expand=True,fill='x',padx=3)
        button(row,'查询',self.lookup_selected,PALE,TEAL).pack(side='left')
        self.options=ttk.Combobox(right,state='readonly',width=20)
        self.options.pack(fill='x',padx=15,pady=5)
        self.options.bind('<<ComboboxSelected>>',self.show_option)
        self.hint=label(right,'输入型号或料号查询',9,MUTED,wraplength=268,justify='left')
        self.hint.pack(fill='x',padx=15)
        button(right,'替换为所选候选',self.replace,PALE,TEAL).pack(fill='x',padx=15,pady=6)
        label(right,'引脚与网络  /  JSON',10,INK,True).pack(anchor='w',padx=15,pady=4)
        self.edit=ScrolledText(right,undo=True,width=20,height=3,bg='#f5f8fb',fg=INK,
                               font=('Consolas',10),bd=0,padx=9,pady=7,wrap='word')
        self.edit.pack(fill='both',expand=True,padx=15)
        center=tk.Frame(body,bg=WHITE)
        center.pack(fill='both',expand=True,padx=12)
        head=tk.Frame(center,bg=WHITE)
        head.pack(fill='x',padx=12,pady=7)
        self.heading=label(head,'原理图识别画布',11,INK,True)
        self.heading.pack(side='left')
        button(head,'全图',lambda:self.focus(0),BG).pack(side='right')
        self.overlay=tk.BooleanVar(value=True)
        tk.Checkbutton(head,text='标注',variable=self.overlay,command=self.draw,bg=WHITE,
                       fg=MUTED,font=(FONT,10),activebackground=WHITE).pack(side='right',padx=6)
        legend=tk.Frame(center,bg=WHITE)
        legend.pack(side='bottom',fill='x')
        self.legend={}
        for col in (GREEN,GOLD,RED):
            self.legend[col]=label(legend,color=col,bold=True)
            self.legend[col].pack(side='left',padx=10,pady=10)
        self.canvas=tk.Canvas(center,bg='#e2eaf0',highlightthickness=0,cursor='crosshair')
        self.canvas.pack(fill='both',expand=True,padx=8)
        self.canvas.bind('<Configure>',self.draw)
        self.canvas.bind('<Button-1>',self.hit)
        self.canvas.bind('<Double-Button-1>',self.zoom_module)

    def listbox(self,parent,height,callback,expand=False):
        wrap=tk.Frame(parent,bg=WHITE)
        wrap.pack(fill='both',expand=expand,padx=7,pady=3)
        scroll=ttk.Scrollbar(wrap)
        box=tk.Listbox(wrap,width=8,height=height,font=(FONT,11),bg=WHITE,fg=INK,
                       activestyle='none',bd=0,highlightthickness=0,selectbackground=PALE,
                       selectforeground=TEAL,exportselection=False,yscrollcommand=scroll.set)
        scroll.configure(command=box.yview)
        scroll.pack(side='right',fill='y')
        box.pack(fill='both',expand=True)
        box.bind('<<ListboxSelect>>',callback)
        return box

    def check_cli(self):
        self.cli.configure(state='disabled')
        future=self.pool.submit(_run,'session','list')
        def poll():
            if not future.done():self.r.after(200,poll);return
            ok=not future.exception()
            self.cli.configure(state='normal',text='●  嘉立创 CLI 已连接' if ok else '●  CLI 不可用 · 重试',
                               fg='#63e8c6' if ok else '#ffba86')
        poll()

    def pick(self):
        if self.busy:return
        p=filedialog.askopenfilename(filetypes=[('原理图','*.png *.jpg *.jpeg *.bmp')])
        if p:
            try:self.load(p)
            except Exception as e:messagebox.showerror('打开失败',str(e))

    def load(self,p):
        im=Image.open(p).convert('RGB')
        self.boxes=regions(im)
        self.im=im
        self.names={}
        self.index=0
        self.parts={};self.issues=[];self.confirmed=set();self.evidence=[]
        self.viewkey=None
        self.refresh()
        self.set_progress(0)
        self.status.set(f'{Path(p).name}  ·  选中左侧模块可单独识别，双击画布可放大模块。')

    def restore(self):
        if self.busy:return
        f=filedialog.askopenfilename(filetypes=[('复核文件','*.json')])
        if not f:return
        try:
            d=json.loads(Path(f).read_text(encoding='utf-8-sig'))
            if d.get('image_size') and list(self.im.size)!=d['image_size']:raise ValueError('请先打开对应尺寸的原图')
            parts=validate(d['parts']) if d['parts'] else {}
            issues=[str(i) for i in d.get('issues',[])]
            if d.get('notes'):issues.append(str(d['notes']))
            self.names=d.get('module_names',{})
            self.evidence=d.get('evidence',[])
            self.parts=parts;self.issues=issues
            self.confirmed=set(d.get('confirmed',[])) & parts.keys()
            self.index=0
            self.refresh()
            self.set_progress(100)
            self.status.set('已导入复核结果，请核对原图及器件位置。')
        except Exception as e:messagebox.showerror('导入失败',str(e))

    def save(self):
        if self.busy or not self.commit_edit():return
        f=filedialog.asksaveasfilename(defaultextension='.json',filetypes=[('复核文件','*.json')])
        if f:
            data=dict(parts=self.parts,issues=self.issues,confirmed=sorted(self.confirmed),
                      image_size=list(self.im.size),evidence=self.evidence,module_names=self.names)
            Path(f).write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf8')
            self.status.set('已保存复核结果 '+f)

    def box_for(self,point):
        x,y=point
        return next((i for i,(l,t,r,b) in enumerate(self.boxes,1) if l<=x<r and t<=y<b),0)

    def color(self,ref):
        if ref not in self.parts:return RED
        return GREEN if ref in self.confirmed else GOLD

    def refresh(self,preferred=None):
        self.marks={}
        for row in self.evidence:
            for e in row if isinstance(row,list) else [row]:
                if isinstance(e,dict) and isinstance(e.get('ref'),str) and isinstance(e.get('center'),list) and len(e['center'])==2:
                    self.marks[e['ref']]=e
        self.points={k:e['center'] for k,e in self.marks.items()}
        self.points.update({k:o['center'] for k,o in self.parts.items()})
        self.groups=[list(self.points)]+[[] for _ in self.boxes]
        for k,p in self.points.items():
            i=self.box_for(p)
            if i:self.groups[i].append(k)
        self.modules.delete(0,'end')
        for i,refs in enumerate(self.groups):
            items={k:self.parts[k] for k in refs if k in self.parts}
            name=module_name(items) or f'区域 {i:02d}'
            if len(items)<len(refs) and name=='阻容网络':
                name='接口模块' if any(re.fullmatch(r'(P|J|CN)d+',k) for k in refs) else f'区域 {i:02d}'
            name=self.names.get(str(i),name) if i else '全部模块'
            colors={self.color(k) for k in refs}
            mark,col=(' !',RED) if RED in colors else (' ●',GOLD) if GOLD in colors else (' ✓',GREEN) if colors else (' ·',MUTED)
            self.modules.insert('end',f'{mark}  {name}   {len(refs)}')
            self.modules.itemconfig(i,fg=col if i else INK,selectforeground=col if i else INK)
        self.modules.selection_set(self.index);self.modules.see(self.index)
        self.refs=self.groups[self.index]
        self.list.delete(0,'end')
        for i,k in enumerate(self.refs):
            self.list.insert('end','  ●   '+k+('   冲突' if k not in self.parts else ''))
            self.list.itemconfig(i,fg=self.color(k),selectforeground=self.color(k))
        for col,name in zip(self.legend,['已确认','待复核','冲突 / 未匹配']):
            self.legend[col].configure(text=f'● {name}  {sum(self.color(k)==col for k in self.refs)}')
        self.heading.configure(text='原理图识别画布' if not self.index else f'模块 {self.index:02d}  /  局部视图')
        self.show(preferred if preferred in self.refs else next(iter(self.refs),None))

    def rename(self):
        if self.busy or not self.commit_edit():return
        if not self.index:
            self.status.set('请先选择左侧的单个模块。');return
        name=simpledialog.askstring('模块名称','输入模块名，留空恢复自动命名',parent=self.r)
        if name is None:return
        if name.strip():self.names[str(self.index)]=name.strip()[:12]
        else:self.names.pop(str(self.index),None)
        self.refresh(self.ref)

    def focus(self,index):
        if self.busy:return
        if not self.commit_edit():
            self.modules.selection_clear(0,'end');self.modules.selection_set(self.index);return
        self.index=index
        self.refresh(self.ref)

    def switch(self,event):
        if self.modules.curselection():self.focus(self.modules.curselection()[0])

    def select(self,*args):
        if self.list.curselection():
            k=self.refs[self.list.curselection()[0]]
            if not self.busy and self.commit_edit():self.show(k)
            else:self.highlight()

    def highlight(self):
        self.list.selection_clear(0,'end')
        if self.ref in self.refs:
            i=self.refs.index(self.ref)
            self.list.selection_set(i);self.list.see(i)

    def show(self,ref):
        self.ref=ref
        self.confirm_btn.configure(text='撤销确认' if ref in self.confirmed else '确认器件')
        self.highlight()
        self.edit.config(state='normal')
        self.edit.delete('1.0','end')
        self.query.delete(0,'end')
        self.options.set('');self.options['values']=()
        self.candidates=[]
        self.hint.configure(text='输入型号或料号查询')
        if ref in self.parts:
            obj=self.parts[ref]
            code=obj['device'];entry=definition(obj)
            self.info.config(text=f"位号    {ref}    ·    {len(obj['nets'])} 脚\n型号    {entry.get('name',code)}\n封装    {entry.get('package','待核对')}")
            pose=self.marks.get(ref,{}).get('alignment')
            if pose:
                hits=sum(bool(p[3]) for p in pose['pins'].values())
                self.hint.configure(text=f"原图引脚   青色命中 {hits} / {len(pose['pins'])}，灰色待核对\n{pose['rotation']}°  "+('镜像' if pose['mirror'] else '无镜像')+('  ·  脚序待核对' if pose['ambiguous'] else ''))
            self.query.insert(0,code)
            self.edit.insert('end',json.dumps(obj,indent=2,ensure_ascii=False))
        else:
            self.info.config(text=f'{ref}  ·  未匹配，查询后可逐脚替换' if ref else '请选择器件或开始识别')
            if ref:self.query.insert(0,self.marks[ref].get('pending',{}).get('device',''))
            if ref:self.edit.insert('end','\n'.join(s for s in self.issues if ref in s) or '无有效引脚数据，请复核原图。')
            self.edit.config(state='disabled')
        self.edit.edit_reset()
        self.edit.edit_modified(False)
        self.draw()

    def draw(self,*args):
        c=self.canvas
        w,h=c.winfo_width(),c.winfo_height()
        if w<5 or h<5:return
        c.delete('all')
        box=self.boxes[self.index-1] if self.index else (0,0,*self.im.size)
        l,t,r,b=box
        z=max(.001,min((w-28)/(r-l),(h-28)/(b-t)))
        self.scale=z
        self.origin=(w/2-(r+l)/2*z,h/2-(b+t)/2*z)
        def pos(x,y):return self.origin[0]+x*z,self.origin[1]+y*z
        key=(box,w,h)
        if key!=self.viewkey:
            self.pic=ImageTk.PhotoImage(self.im.crop(box).resize((max(1,round(z*(r-l))),max(1,round(z*(b-t)))),Image.Resampling.LANCZOS))
            self.viewkey=key
        c.create_image(w/2,h/2,image=self.pic)
        if not self.overlay.get():return
        for k in self.refs:
            for _,line in self.parts.get(k,{}).get('wires',[]):
                pts=[pos(*(self.parts[a]['center'] if isinstance(a,str) else (a,b))) for a,b in zip(line[::2],line[1::2])]
                c.create_line(*pts,fill='#168fa3',dash=(4,4),width=2)
        for k in sorted(self.refs,key=lambda x:x==self.ref):
            x,y=pos(*self.points[k]);col=self.color(k)
            a,d=self.marks.get(k,{}).get('size',[48,32])
            a=max(7,a*z/2+2);d=max(7,d*z/2+2)
            if k==self.ref:
                c.create_rectangle(x-a-3,y-d-3,x+a+3,y+d+3,outline=INK,width=2)
            c.create_rectangle(x-a,y-d,x+a,y+d,outline=col,width=2)
            if k==self.ref or len(self.refs)<12 or col==RED:
                tag=c.create_text(x,max(10,y-d-13),text=k,fill=WHITE,font=('Segoe UI',9,'bold'))
                x1,y1,x2,y2=c.bbox(tag)
                bg=c.create_rectangle(x1-4,y1-1,x2+4,y2+1,fill=col,outline='')
                c.tag_lower(bg,tag)
        pose=self.marks.get(self.ref,{}).get('alignment')
        if pose:
            for pin,(x,y,angle,hit) in pose['pins'].items():
                u,v=pos(x,y)
                col='#007d99' if hit else '#697782'
                c.create_oval(u-3,v-3,u+3,v+3,outline=WHITE,fill=col)
                if z>1.3:
                    dx,dy={0:(1,0),90:(0,-1),180:(-1,0),270:(0,1)}[angle]
                    c.create_text(u+15*dx,v+15*dy,text=pin,fill=col,font=('Segoe UI',8,'bold'))

    def point(self,event):
        return tuple((p-o)/self.scale for p,o in zip((event.x,event.y),self.origin))

    def hit(self,event):
        if self.busy or not self.refs:return
        x,y=self.point(event)
        hits=[]
        for k in self.refs:
            a,b=self.points[k];w,h=self.marks.get(k,{}).get('size',[48,32])
            if abs(x-a)<=max(w/2+3,10/self.scale) and abs(y-b)<=max(h/2+3,10/self.scale):
                hits.append(((x-a)**2+(y-b)**2,k))
        if hits and self.commit_edit():self.show(min(hits)[1])

    def zoom_module(self,event):
        self.focus(0 if self.index else self.box_for(self.point(event)))

    def commit_edit(self):
        if getattr(self,'ref',None) not in self.parts or not self.edit.edit_modified():return True
        return self.apply()

    def apply(self):
        if self.busy or self.ref not in self.parts:return False
        try:
            obj=json.loads(self.edit.get('1.0','end'))
            data=dict(self.parts);data[self.ref]=obj
            validate(data)
            if obj!=self.parts[self.ref]:
                if any('wires' in o for o in data.values()):
                    if not messagebox.askyesno('连接方式','纠错后将使用网络短线替代原图走线，继续吗？'):return False
                    data={k:{a:b for a,b in v.items() if a!='wires'} for k,v in data.items()}
                    self.confirmed.clear()
                self.confirmed.discard(self.ref)
                self.marks.get(self.ref,{}).pop('alignment',None)
                self.parts=data
            if self.index and self.box_for(obj['center'])!=self.index:self.index=0
            self.refresh(self.ref)
            self.status.set('已应用，请检查极性和脚序。')
            return True
        except Exception as e:
            self.status.set('编辑无效，请修改后再操作。'+str(e))
            return False

    def confirm(self):
        if self.busy or self.ref not in self.parts:
            self.status.set('请先选择有完整引脚数据的器件。');return
        if self.commit_edit():
            self.confirmed.symmetric_difference_update([self.ref])
            self.refresh(self.ref)
            self.status.set(f'{self.ref} 已确认，再次点击可撤销。' if self.ref in self.confirmed else f'{self.ref} 已撤销确认。')

    def lookup_selected(self):
        if self.busy or not self.commit_edit():return
        q=self.query.get().strip()
        if not q:
            self.status.set('请先在右侧输入型号或料号。');self.query.focus_set();return
        self.options.set('');self.options['values']=()
        self.candidates=[]
        self.job(search,q)

    def show_option(self,*args):
        i=self.options.current()
        if i>=0:self.hint.config(text=self.candidates[i].get('footprintName') or '封装未知')

    def replace(self):
        if self.busy:return
        i=self.options.current()
        if i<0 or self.ref not in self.points:
            self.status.set('请先选中器件并查询官方候选。');return
        row=self.candidates[i]
        if not self.commit_edit():return
        self.job(candidate,row)

    def review_candidate(self,code,entry):
        ref=self.ref
        mark=self.marks.get(ref,{})
        source=dict(self.parts.get(ref) or mark.get('pending') or {})
        source['center']=self.points[ref]
        old=old_mapping(source)
        labels=source.get('pin_names') or definition(source).get('pins',{})
        if not isinstance(labels,dict):labels={}
        w=tk.Toplevel(self.r)
        w.title('替换前核对物理引脚')
        w.configure(bg=WHITE,padx=18,pady=14)
        w.transient(self.r)
        label(w,f"{ref}  →  {code}   {entry['name']}",12,TEAL,True).pack(anchor='w')
        label(w,entry['package']).pack(anchor='w')
        label(w,'按脚号预填，请逐脚确认。空白网络需手动填写。',10,GOLD).pack(anchor='w',pady=6)
        extra=set(old)-set(entry['pins'])
        if extra:label(w,'未映射的原引脚  '+', '.join(f'{k}={old[k]}' for k in sorted(extra)),color=RED,wraplength=550).pack(anchor='w')
        frame=tk.Frame(w,bg=WHITE)
        frame.pack(fill='both',expand=True)
        canvas=tk.Canvas(frame,bg=WHITE,width=570,height=min(340,40*(len(entry['pins'])+1)),highlightthickness=0)
        scroll=ttk.Scrollbar(frame,command=canvas.yview)
        canvas.configure(yscrollcommand=scroll.set)
        scroll.pack(side='right',fill='y');canvas.pack(side='left',fill='both',expand=True)
        grid=tk.Frame(canvas,bg=WHITE)
        canvas.create_window(0,0,window=grid,anchor='nw')
        grid.bind('<Configure>',lambda e:canvas.configure(scrollregion=canvas.bbox('all')))
        for j,name in enumerate(['脚号','原脚名','官方脚名','网络']):
            label(grid,name,10,MUTED,True).grid(row=0,column=j,sticky='w',padx=7)
        fields={}
        for i,(k,name) in enumerate(entry['pins'].items(),1):
            for j,text in enumerate([k,labels.get(k,'—'),name]):
                label(grid,str(text),width=[7,13,15][j],wraplength=120).grid(row=i,column=j,sticky='w',padx=7)
            box=ttk.Entry(grid,width=20)
            box.grid(row=i,column=3,pady=4,padx=7)
            box.insert(0,old.get(k) or '')
            fields[k]=box
        def accept():
            try:
                data=update_part(self.parts,ref,source,code,entry,{k:b.get() for k,b in fields.items()})
            except (ValueError,KeyError,TypeError) as exc:
                messagebox.showerror('请核对引脚',str(exc),parent=w);return
            routed=any('wires' in o for o in self.parts.values())
            if routed and not messagebox.askyesno('原图走线','替换会将全图走线改为网络短线，继续吗？',parent=w):return
            if routed:self.confirmed.clear()
            self.parts=data
            self.confirmed.discard(ref)
            mark.pop('alignment',None);mark.pop('pending',None)
            self.issues.insert(0,f'{ref} 已人工替换为 {code}，原识别记录仅供参考，请核对脚序与封装')
            w.destroy()
            self.refresh(ref)
            self.status.set(f'{ref} 已替换为 {code}，请检查后点击「确认器件」。')
        button(w,'已核对引脚，应用替换',accept,TEAL,WHITE).pack(side='right',pady=8)
        button(w,'取消',w.destroy).pack(side='right')
        w.grab_set()

    def report(self,title,lines):
        w=tk.Toplevel(self.r);w.title(title)
        box=ScrolledText(w,width=76,height=22,wrap='word',font=(FONT,10),padx=15,pady=12)
        box.pack(fill='both',expand=True)
        box.insert('end','\n\n'.join(lines));box.configure(state='disabled')

    def details(self):
        self.report('识别复核',[f'候选 {len(self.parts)} 个，人工确认 {len(self.confirmed)} 个。请核对脚序、极性和网络。',*self.issues])

    def network(self):
        if self.busy or not self.commit_edit():return
        if not self.parts:self.status.set('请先识别器件。');return
        try:
            lines=inspect_nets(self.parts)
            self.report('网络检查',[f'共 {len(lines)} 个网络。仅检查当前草稿结构和端点，单端网络可能是外部接口。未执行 EDA 电气规则检查。',*lines])
        except Exception as e:messagebox.showerror('网络异常',str(e))

    def segment(self):
        if self.busy:return
        boxes=[self.boxes[self.index-1]] if self.index else self.boxes
        if not messagebox.askyesno('智能识别',f'向 {os.getenv("VISION_URL") or DEEPSEEK} 发送 {len(boxes)} 个裁剪区域，按次计费。随后通过 CLI 查询官方器件库。本次结果会替换整个列表，继续吗？'):return
        self.job(analyze,self.im,boxes,self.update_stage,None,True)

    def run(self,mode):
        if self.busy:return
        if mode=='AI':
            if messagebox.askyesno('整图模型识别','将图片发送到 '+(os.getenv('VISION_URL') or DEEPSEEK)+'，随后通过 CLI 查询官方器件库，结果将替换当前列表。继续吗？'):
                self.job(whole,self.im,self.update_stage,True)
        else:self.job(local,self.im,mode)

    def generate(self):
        if self.busy or not self.commit_edit():return
        if not self.parts:self.status.set('请先识别器件。');return
        if not messagebox.askyesno('生成工程草稿',f'将生成全部模块的 {len(self.parts)} 个有效候选，已人工确认 {len(self.confirmed)} 个。冲突与未匹配项将跳过，生成后仍需复核。继续吗？'):return
        self.job(build,self.parts)

    def update_stage(self,text):
        self.progress=text

    def set_progress(self,n):
        self.meter.stop()
        if n is None:
            self.meter.config(mode='indeterminate');self.meter.start(16)
            self.percent.config(text='…')
        else:
            self.meter.config(mode='determinate',value=n)
            self.percent.config(text=f'{n}%')

    def job(self,fn,*args):
        self.busy=True
        self.edit.config(state='disabled')
        self.progress={build:'正在生成并回读工程…',search:'正在查询官方器件库…',candidate:'正在读取候选的官方引脚…'}.get(fn,'正在分析图片…')
        self.set_progress(None)
        f=self.pool.submit(fn,*args)
        def poll():
            if not f.done():
                msg=self.progress
                self.status.set(msg)
                ratio=re.search(r'(\d+)/(\d+)$',msg)
                if ratio and '分区识别' in msg:
                    i,total=map(int,ratio.groups())
                    self.set_progress(round(100*(i-1)/total))
                    self.percent.config(text=f'{i}/{total}')
                elif self.meter['mode']=='determinate':self.set_progress(None)
                self.r.after(150,poll);return
            self.busy=False
            if self.ref in self.parts:self.edit.config(state='normal')
            try:
                result=f.result()
                if fn==build:self.status.set('工程回读通过  '+str(result))
                elif fn==candidate:
                    self.status.set('请逐脚核对候选器件。')
                    self.review_candidate(*result)
                elif fn==search:
                    self.candidates=result
                    self.options['values']=[f"{x.get('supplierId') or '—'}  {x.get('name')}" for x in result]
                    if result:self.options.current(0);self.show_option()
                    else:self.hint.config(text='未找到候选')
                    self.status.set(f'官方库返回 {len(result)} 个候选，请核对型号与封装。')
                else:
                    if fn==local:self.parts,self.issues,self.evidence=result,[],[]
                    else:self.parts,self.issues,self.evidence=result
                    if fn!=analyze:self.index=0
                    self.confirmed.clear()
                    self.refresh()
                    self.status.set(f'已识别 {len(self.parts)} 个有效候选，{len(self.issues)} 条提示。点击「复核详情」查看。')
                self.set_progress(100)
            except Exception as e:
                self.set_progress(0)
                self.status.set('操作未完成，请查看错误详情。')
                messagebox.showerror('操作未完成',str(e))
        poll()


if __name__=='__main__':
    root=tk.Tk();Studio(root);root.mainloop()


