from PIL import Image,ImageDraw,ImageFont
im=Image.new('RGB',(1250,800),'white')
d=ImageDraw.Draw(im)
for i,(title,nets) in enumerate([('D1 1N4148',['VCC','NODE']),('LED1 LED_0603-R',['GND','LIGHT']),('Q1 SS8050',['GND','BASE','NODE']),('U1 LM358P',['OUT','NEG','POS','GND','PLUS','MINUS','CTRL','VCC'])]):
 x=165+i*305
 for j,s in enumerate([title]+[f'{k}  {n}' for k,n in enumerate(nets,1)]):
    d.text((x,80+j*76),s,font=ImageFont.truetype('arialbd.ttf',31),anchor='mm',fill='#102e56')
im.save('pinlist.png')
