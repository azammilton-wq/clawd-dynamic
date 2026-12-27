import sys;from PIL import Image,ImageDraw
n=sys.argv[2:];c=8;w,h=230,409;S=Image.new('RGB',(w*c,(h+4)*-(-len(n)*2//c)))
for i,x in enumerate(n):
    for k in(0,1):
        j=i*2+k
        try:im=Image.open(f'out/board/{x}_{k}.png').convert('RGB').resize((w-3,h))
        except Exception:continue
        ImageDraw.Draw(im).text((5,4),x+'ab'[k],fill='yellow');S.paste(im,((j%c)*w,(j//c)*(h+4)))
S.save(sys.argv[1])
