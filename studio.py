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

class Studio:
    def __init__(self,r):
        self.r=r;r.title('CircuitBridge AI   /   原理图重建');r.geometry('1180x760')
        self.pool=ThreadPoolExecutor(1);self.busy=False;self.parts={}
        bar=tk.Frame(r,bg='#102338');bar.pack(fill='x')
        tk.Label(bar,text='CircuitBridge  AI',fg='#66efcf',bg='#102338',font=('Segoe UI',17,'bold')).pack(side='left',padx=20,pady=14)
        for title,cmd in [('打开图片',self.pick),('阻容走线',lambda:self.run('RC')),('555 识别',lambda:self.run('OCR')),('引脚表',lambda:self.run('Pins')),('模型识别',lambda:self.run('AI')),('查询官方库',self.lookup_selected),('复核详情',self.details),('应用纠错',self.apply),('生成工程',self.generate)]:
            ttk.Button(bar,text=title,command=cmd).pack(side='left',padx=5,ipady=5)
        self.status=tk.StringVar()
        ttk.Label(r,textvariable=self.status,padding=12).pack(side='bottom',fill='x')
        panel=ttk.Frame(r,padding=12);panel.pack(side='right',fill='y')
        self.area=ttk.Combobox(panel,state='readonly')
        self.area.pack(fill='x')
        self.area.bind('<<ComboboxSelected>>',self.draw)
        ttk.Button(panel,text='分区识别 · CV + 大模型 + CLI',command=self.segment).pack(fill='x')
        ttk.Label(panel,text='器件和引脚   /   按编号从 1 开始',padding=5).pack()
        ttk.Button(panel,text='导入复核 JSON',command=self.restore).pack(fill='x')
        self.list=tk.Listbox(panel,width=42,height=10,font=('Consolas',11),exportselection=False)
        self.list.pack();self.list.bind('<<ListboxSelect>>',self.select)
        ttk.Label(panel,text='编辑选中器件后，点击「应用纠错」',padding=8).pack()
        self.edit=tk.Text(panel,width=42,height=15,font=('Consolas',11),undo=True);self.edit.pack(fill='y',expand=True)
        self.canvas=tk.Canvas(r,bg='#e6edf3',highlightthickness=0);self.canvas.pack(fill='both',expand=True)
        self.canvas.bind('<Configure>',self.draw)
        self.load(Path(__file__).with_name('network.png'))
    def segment(self):
        if self.busy:return
        i=self.area.current()
        boxes=self.boxes[i-1:i] if i>0 else self.boxes
        if not messagebox.askyesno('分区识别',f'向 {(os.getenv("VISION_URL") or DEEPSEEK)} 发送 {len(boxes)} 个裁剪区域，按次计费。随后通过 CLI 查询官方器件库。结果将替换当前列表，继续吗？'):return
        self.progress='准备分区'
        self.job(analyze,self.im,boxes,lambda s:setattr(self,'progress',s))
    def restore(self):
        if self.busy:return
        f=filedialog.askopenfilename(filetypes=[('复核文件','*.json')])
        if not f:return
        try:
            d=json.loads(Path(f).read_text(encoding='utf-8-sig'))
            if d.get('image_size') and list(self.im.size)!=d['image_size']:raise ValueError('请先打开对应尺寸的原图')
            parts=validate(d['parts'])
            issues=[str(i) for i in d.get('issues',[])]
            self.parts=parts;self.issues=issues+[d.get('notes') or '导入数据，请与原图核对']
            self.refresh();self.status.set('已导入复核结果，请核对原图及器件位置。');self.details()
        except Exception as e:messagebox.showerror('导入失败',str(e))
    def pick(self):
        if self.busy:return
        p=filedialog.askopenfilename(filetypes=[('原理图','*.png *.jpg *.jpeg *.bmp')])
        if p:self.load(p)
    def load(self,p):
        self.issues=[];self.im=Image.open(p).convert('RGB');self.parts={}
        self.boxes=regions(self.im)
        self.area['values']=[f'全部区域（{len(self.boxes)}）']+[f'区域 {i}   {x},{y} — {a},{b}' for i,(x,y,a,b) in enumerate(self.boxes,1)]
        self.area.current(0);self.refresh()
        self.status.set(Path(p).name+'    请选择识别方式。模型识别会发送图片，其他方式在本机运行。')
    def refresh(self,index=0):
        self.list.delete(0,'end');self.edit.delete('1.0','end')
        for ref,o in self.parts.items():self.list.insert('end',ref+'  '+o['device']+'  '+','.join(o['nets']))
        if self.parts:self.list.selection_set(index);self.select()
        self.draw()
    def select(self,*args):
        if not self.list.curselection():return
        self.ref=list(self.parts)[self.list.curselection()[0]]
        self.edit.delete('1.0','end');self.edit.insert('end',json.dumps(self.parts[self.ref],indent=2));self.draw()
    def lookup_selected(self):
        if not getattr(self, 'ref', None):
            messagebox.showinfo('官方器件库','请先选择一个器件。'); return
        from jlc_live import search
        query=str(self.parts[self.ref].get('device',''))
        self.status.set('正在查询嘉立创官方器件库…')
        f=self.pool.submit(search,query)
        def poll():
            if not f.done(): self.r.after(200,poll); return
            try:
                rows=f.result()
                self.status.set(f'官方库返回 {len(rows)} 个候选，请核对后再生成。')
                self.issues.append(query+' 官方库候选\n'+json.dumps(rows[:5],ensure_ascii=False,indent=2))
                self.details()
            except Exception as e: messagebox.showerror('查询失败',str(e))
        poll()
    def draw(self,*args):
        c=self.canvas;c.delete('all')
        w,h=c.winfo_width(),c.winfo_height()
        z=max(.001,min((w-32)/self.im.width,(h-32)/self.im.height))
        self.pic=ImageTk.PhotoImage(self.im.resize((max(1,int(z*self.im.width)),max(1,int(z*self.im.height)))))
        c.create_image(w/2,h/2,image=self.pic)
        def pos(x,y):return w/2+(x-self.im.width/2)*z,h/2+(y-self.im.height/2)*z
        for i,(x,y,a,b) in enumerate(self.boxes,1):
            if self.area.current() in (0,i):
                c.create_rectangle(*pos(x,y),*pos(a,b),outline='#008778',width=2)
                c.create_text(*pos(x+12,y+12),text=str(i),fill='#008778')
        for ref,o in self.parts.items():
            for _,line in o.get('wires',[]):
                pts=[pos(*(self.parts[a]['center'] if isinstance(a,str) else (a,b))) for a,b in zip(line[::2],line[1::2])]
                c.create_line(*pts,fill='#168fa3',dash=(4,4),width=2)
            x,y=pos(*o['center']);col='#e45e2b' if ref==self.ref else '#1261bb'
            c.create_rectangle(x-28,y-19,x+28,y+19,outline=col,width=2)
            c.create_text(x,y-31,text=ref,fill=col,font=('Segoe UI',11,'bold'))
    def apply(self):
        if self.busy or not self.parts:return False
        try:
            obj=json.loads(self.edit.get('1.0','end'))
            data=dict(self.parts);data[self.ref]=obj
            if obj!=self.parts[self.ref] and any('wires' in o for o in data.values()):
                if not messagebox.askyesno('连接方式','纠错后将使用网络短线替代原图走线，继续吗？'):return False
                data=[(k,{a:b for a,b in v.items() if a!='wires'}) for k,v in data.items()]
            self.parts=validate(dict(data));self.refresh(list(self.parts).index(self.ref));self.status.set('已应用，生成前请检查极性和脚序。');return True
        except Exception as e:self.status.set(str(e));return False
    def run(self,mode):
        if self.busy:return
        if mode=='AI' and not messagebox.askyesno('模型识别','将图片发送到 '+(os.getenv('VISION_URL') or DEEPSEEK)+'，随后通过 CLI 查询官方器件库，继续吗？'):return
        self.parts={};self.issues=[];self.refresh()
        if mode=='AI':
            self.progress='整图识别中…'
            self.job(whole,self.im,lambda s:setattr(self,'progress',s))
        else:self.job(local,self.im,mode)
    def details(self):
        from tkinter.scrolledtext import ScrolledText
        w=tk.Toplevel(self.r);w.title('识别复核 / 不会自动替换未匹配器件')
        box=ScrolledText(w,width=80,height=22,wrap='word',font=('Microsoft YaHei',11))
        box.pack(fill='both',expand=True)
        box.insert('end','已匹配候选 '+str(len(self.parts))+' 个。请核对脚序、极性和网络。'+chr(10)*2+(chr(10)*2).join(self.issues))
        box.configure(state='disabled')
    def generate(self):
        if self.busy:return
        if not self.parts:
            self.status.set('没有可生成的器件，请先识别或查看复核详情');return
        if self.issues and not messagebox.askyesno('仅生成局部草稿','仍有未匹配器件或不确定项。仅生成右侧列出的候选器件，工程不完整，不能直接制板。继续吗？'):return
        if self.apply():self.job(build,self.parts)
    def job(self,fn,*args):
        self.busy=True;self.status.set('正在生成并回读工程…' if fn==build else '正在分析图片…')
        f=self.pool.submit(fn,*args)
        def poll():
            if not f.done():
                if fn in (whole,analyze):self.status.set(self.progress)
                self.r.after(200,poll);return
            self.busy=False
            try:
                result=f.result()
                if fn==build:self.status.set(('局部草稿回读通过  ' if self.issues else '回读通过  ')+str(result))
                elif fn in (whole,analyze):
                    self.parts,self.issues=result;self.refresh()
                    self.status.set(f'已匹配 {len(self.parts)} 个候选，{len(self.issues)} 条复核提示。请核对原图。')
                    if self.issues:self.details()
                else:
                    self.parts=result;self.refresh();self.status.set(f'{len(result)} 个器件，请核对引脚和器件参数。')
            except Exception as e:
                self.status.set('未完成，请查看错误详情')
                messagebox.showerror('操作未完成',str(e))
        poll()
if __name__=='__main__':
    root=tk.Tk();Studio(root);root.mainloop()


