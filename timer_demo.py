from PIL import Image,ImageDraw,ImageFont
im=Image.new('RGB',(1500,900),'white')
d=ImageDraw.Draw(im)
font=ImageFont.truetype('arialbd.ttf',39)
def label(x,y,text):
    d.text((x,y),text,font=font,anchor='mm',fill='#12479c')
def wire(x,y,end):
    d.line((x,y,end,y),'black',4)
d.rectangle((270,200,520,700),outline='black',width=5)
label(395,140,'U1 NE555P')
for i,(n,m) in enumerate(zip(['GND','TIME','OUTPUT','POWER'],['POWER','DIS','TIME','CTRL'])):
    y=275+i*110
    label(100,y,n);label(690,y,m)
    wire(180,y,270);wire(520,y,610)
    label(310,y,str(i+1));label(480,y,str(8-i))
for i,(ref,left,right) in enumerate([('R1 10K','POWER','DIS'),('R2 10K','DIS','TIME'),('C1 100nF','TIME','GND'),('C2 100nF','CTRL','GND')]):
    y=190+i*180
    label(940,y,left);label(1400,y,right);label(1170,y-65,ref)
    wire(1020,y,1320)
    if i<2:d.rectangle((1100,y-24,1240,y+24),'white','black',4)
    else:
        d.rectangle((1156,y-36,1184,y+36),'white')
        for x in [1156,1184]:d.line((x,y-36,x,y+36),'black',5)
im.save('timer.png')

