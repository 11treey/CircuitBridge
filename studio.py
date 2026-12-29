import tkinter as tk
from tkinter import ttk,filedialog,messagebox
from PIL import ImageTk
from engine import *
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from reconstruct import build

class Studio:
    def __init__(self,r):
        self.r=r;r.title('CircuitBridge AI   /   原理图重建');r.geometry('1180x760')
        self.pool=ThreadPoolExecutor(1);self.busy=False;self.parts={}
        bar=tk.Frame(r,bg='#102338');bar.pack(fill='x')
        tk.Label(bar,text='CircuitBridge  AI',fg='#66efcf',bg='#102338',font=('Segoe UI',17,'bold')).pack(side='left',padx=20,pady=14)
        for title,cmd in [('打开图片',self.pick),('阻容走线',lambda:self.run('RC')),('555 识别',lambda:self.run('OCR')),('引脚表',lambda:self.run('Pins')),('模型识别',lambda:self.run('AI')),('应用纠错',self.apply),('生成工程',self.generate)]:
            ttk.Button(bar,text=title,command=cmd).pack(side='left',padx=5,ipady=5)
        self.status=tk.StringVar()
        ttk.Label(r,textvariable=self.status,padding=12).pack(side='bottom',fill='x')
        panel=ttk.Frame(r,padding=12);panel.pack(side='right',fill='y')
        ttk.Label(panel,text='器件和引脚   /   按编号从 1 开始',padding=5).pack()
        self.list=tk.Listbox(panel,width=42,height=10,font=('Consolas',11),exportselection=False)
        self.list.pack();self.list.bind('<<ListboxSelect>>',self.select)
        ttk.Label(panel,text='编辑选中器件后，点击「应用纠错」',padding=8).pack()
        self.edit=tk.Text(panel,width=42,height=15,font=('Consolas',11),undo=True);self.edit.pack(fill='y',expand=True)
        self.canvas=tk.Canvas(r,bg='#e6edf3',highlightthickness=0);self.canvas.pack(fill='both',expand=True)
        self.canvas.bind('<Configure>',self.draw)
        self.load(Path(__file__).with_name('network.png'))
    def pick(self):
        if self.busy:return
        p=filedialog.askopenfilename(filetypes=[('原理图','*.png *.jpg *.jpeg *.bmp')])
        if p:self.load(p)
    def load(self,p):
        self.im=Image.open(p).convert('RGB');self.parts={};self.refresh()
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
    def draw(self,*args):
        c=self.canvas;c.delete('all')
        w,h=c.winfo_width(),c.winfo_height()
        z=max(.001,min((w-32)/self.im.width,(h-32)/self.im.height))
        self.pic=ImageTk.PhotoImage(self.im.resize((max(1,int(z*self.im.width)),max(1,int(z*self.im.height)))))
        c.create_image(w/2,h/2,image=self.pic)
        def pos(x,y):return w/2+(x-self.im.width/2)*z,h/2+(y-self.im.height/2)*z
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
        if mode=='AI' and not messagebox.askyesno('引脚表',lambda:self.run('Pins')),('模型识别','将图片发送到 '+os.getenv('VISION_URL','未配置')+'，继续吗？'):return
        self.job(local,self.im,mode)
    def generate(self):
        if self.apply():self.job(build,self.parts)
    def job(self,fn,*args):
        self.busy=True;self.status.set('正在生成并回读工程…' if fn==build else '正在分析图片…')
        f=self.pool.submit(fn,*args)
        def poll():
            if not f.done():self.r.after(200,poll);return
            self.busy=False
            try:
                result=f.result()
                if fn==build:self.status.set('回读通过  '+str(result))
                else:
                    self.parts=result;self.refresh();self.status.set(f'{len(result)} 个器件，请核对引脚和器件参数。')
            except Exception as e:self.status.set('未完成  '+str(e)[:120])
        poll()
if __name__=='__main__':
    root=tk.Tk();Studio(root);root.mainloop()

