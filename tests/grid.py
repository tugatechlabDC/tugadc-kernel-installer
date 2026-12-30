from PIL import Image
for t in ("dark","light"):
    ims=[Image.open(f'out/{t}-{n}.png').convert('RGB') for n in ("kernels","compilar","instalados","secureboot")]
    w,h=ims[0].size; g=Image.new('RGB',(w*2+10,h*2+10),'#888')
    for i,m in enumerate(ims): g.paste(m,((i%2)*(w+10),(i//2)*(h+10)))
    g.save(f'out/grid-{t}.png')
ims=[Image.open(f'out/{n}.png').convert('RGB') for n in ("dark-recom","light-recom","dark-sobre","dark-progresso","small-kernels","small-compilar")]
W=max(sum(i.width for i in ims[:3]),sum(i.width for i in ims[3:])); g=Image.new('RGB',(W+20,max(i.height for i in ims[:3])+max(i.height for i in ims[3:])+10),'#888')
x=0
for m in ims[:3]: g.paste(m,(x,0)); x+=m.width+10
x=0;y=max(i.height for i in ims[:3])+10
for m in ims[3:]: g.paste(m,(x,y)); x+=m.width+10
g.save('out/grid-extra.png')
