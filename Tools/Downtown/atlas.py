"""Original procedural game textures. Each UV tile is 512 pixels with a frame gutter."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import random, math
here=Path(__file__).resolve().parent
fonts=Path.home()/'Epic Games/UE_5.9/Engine/Content/Slate/Fonts'
atlas=Image.new('RGB',(4096,2048),'#090e14')
names=['CEDAR & SALT','K I N U','THE PRESS','NORTH COAST','PAPER + INK','BAY ROAST','ATELIER 08','NORI','WILD FLOUR','TIDE ROOM','SABLE','BENTWOOD','NIGHT OWL','OAK & RYE','STILL LIFE','PORTSIDE']
subs=['KITCHEN','RAMEN','COFFEE','OUTFITTERS','BOOKS','ESPRESSO','STUDIO','SUSHI','BAKERY','OYSTER BAR','DESIGN','TAVERN','VINYL','BISTRO','FLORIST','MARKET']
colors=['#6d2921','#183443','#255049','#273043','#794e2d','#312921','#364456','#96392a']
ink='#090e15'
for i in range(32):
    r=random.Random(830+i)
    img=Image.new('RGB',(512,512),ink)
    draw=ImageDraw.Draw(img)
    def box(x,y,w,h,c): draw.rectangle((x,y,x+w,y+h),fill=c)
    def dot(x,y,w,h,c): draw.ellipse((x-w,y-h,x+w,y+h),fill=c)
    def text(x,y,t,size,c,style='Medium'):
        draw.text((x,y),t,font=ImageFont.truetype(str(fonts/('Roboto-'+style+'.ttf')),size),anchor='mm',fill=c)
    def pole(x,y,h,c): box(x,y,3,h,c)
    def lamp(x,y,s):
        pole(x,0,y,ink)
        dot(x,y,s,s,'#ffb35e')
        dot(x,y,s*.7,s*.7,'#fff5ba')
        draw.polygon([(x-s,y),(x-s*.55,y-s),(x+s*.55,y-s),(x+s,y)],fill='#342118')
    def plant(x,y):
        box(x-16,y-31,32,31,'#562e1f')
        for j in range(15):
            a=x+r.randint(-27,27); b=y-r.randint(40,104)
            draw.line((x,y-30,a,b),'#38452b',3)
            dot(a,b,7,12,r.choice(['#1a3827','#405739','#304a39']))
    if i<24:
        accent=colors[i%8]
        # Back wall, cove lighting and long shelving
        for y in range(512):
            t=.44+.56*math.exp(-((y-185)/123)**2)
            box(0,y,511,1,tuple(int(c*t) for c in [(156,87,45),(122,89,68),(100,76,51),(86,77,73)][i%4]))
        for x in range(0,512,22):box(x,0,2,512,'#503428')
        for x in [14,178,337,490]:box(x,95,9,284,'#241812')
        for y in [210,273,336]:
            box(0,y,512,9,'#221512')
            box(0,y+9,512,3,'#efa756')
            for x in range(8,500,16):
                h=r.randrange(14,39)
                c=r.choice(['#38271a','#233621','#865025','#b07738','#452620','#231a1b'])
                if i%4==0:box(x,y-h,12,h,c);box(x,y-h+3,12,3,'#cc9c64')
                else:
                    box(x,y-h,11,h,c);box(x+3,y-h-9,5,10,c);box(x+1,y-h+7,9,8,'#bc975e')
        box(0,363,512,148,'#301c17')
        for x in range(0,512,10):box(x,370,3,142,'#563123')
        box(0,350,512,14,'#201612');box(0,365,512,3,'#edaa62')
        if i%3:
            box(178,147,145,105,'#c3864b');box(181,150,139,99,'#152124')
            text(250,169,'MENU' if i<16 else 'TONIGHT',14,'#ffe5ad')
            for y in range(186,241,10):
                box(194,y,r.randrange(40,79),2,'#cfbd97');box(293,y,11,2,'#cfbd97')
        for x in (67,422) if i%2 else (70,250,430):lamp(x,r.randrange(138,191),18)
        for x in [64,165,372,462]:
            box(x-24,391,48,11,ink)
            for k in [-19,16]:pole(x+k,401,90,ink)
            box(x-16,450,32,4,ink)
        plant(36 if i%2 else 464,480)
        if i<16:
            # Ribbed transom, brass rails and an inset entrance
            box(0,0,512,103,accent)
            box(12,12,488,2,'#b39160');box(12,94,488,2,'#bc925a')
            text(256,46,names[i],39,'#ffedbd','Bold' if i%2 else 'Light')
            text(256,78,'  '.join(subs[i]),13,'#f9ce8c')
            box(0,103,512,8,ink);box(0,111,512,4,'#ffcb78')
            for x in [8,169,315,493]:box(x,114,10,390,ink)
            box(0,204,512,8,ink);box(0,481,512,31,ink)
            box(329,216,158,260,'#17232a');box(336,224,143,245,'#44342b')
            box(342,230,131,176,'#191e22');box(346,234,123,165,'#45362e')
            box(350,318,6,63,'#f6c679');box(356,270,104,35,ink)
            text(408,288,'O P E N',20,'#ff9761','Bold')
            for x in range(16,312,24):box(x,115,3,89,ink)
            # Different retail displays in the left-hand bay.
            if i in (3,4,6,10,12,14,15):
                box(17,119,294,359,'#2b2726')
                for y in range(120,478):
                    t=.35+.65*math.exp(-((y-284)/132)**2)
                    box(18,y,293,1,tuple(int(c*t) for c in ((76,96,99) if i%2 else (141,92,62))))
                if i in (3,6,10):
                    for x,c in [(85,'#bc7a4a'),(220,'#cbd0bf')]:
                        pole(x,217,223,'#b89360');box(x-29,441,58,5,ink)
                        dot(x,241,15,21,'#e5bf96')
                        draw.polygon([(x-32,268),(x-51,330),(x-37,334),(x-25,311),(x-32,392),(x+32,392),(x+25,311),(x+37,334),(x+51,330),(x+32,268),(x+10,261),(x,273),(x-10,261)],fill=c)
                        pole(x,270,119,'#664935');box(x-27,322,54,5,'#473127')
                elif i==14:
                    for x in (47,115,187,268):
                        plant(x,446)
                        for j in range(14):
                            a=x+r.randint(-28,28);b=r.randint(280,363)
                            draw.line((x,421,a,b),'#23422c',2)
                            dot(a,b,8,8,r.choice(['#ffa588','#ab3649','#ffc78f','#f1d4b1']))
                else:
                    for y in [265,346,429]:
                        box(18,y,292,8,'#201815');box(18,y+9,292,3,'#fcbb70')
                        if i==12:
                            for x in [57,126,199,268]:
                                box(x-30,y-61,59,60,r.choice(['#906758','#31647a','#a54132']))
                                dot(x,y-30,23,23,ink);dot(x,y-30,8,8,'#e3a268')
                        else:
                            for x in range(24,300,14):
                                h=r.randint(32,60)
                                box(x,y-h,11,h,r.choice(['#38625f','#ca8e55','#a44135','#d2b696','#624645']))
                                box(x+1,y-h+6,9,3,'#e7b77e')
                lamp(83,153,13);lamp(237,153,13)
                box(143,113,8,366,ink);box(16,190,299,8,ink)
            if i in (1,7,9,13):
                for x in range(14,314,51):
                    box(x,120,47,123,accent)
                    dot(x+22,192,13,18,'#f2cd96')
                    pole(x+21,177,30,accent)
                for x in (66,242):
                    pole(x,243,45,ink)
                    dot(x,298,19,32,'#ff8d4c')
                    for y in range(274,326,8):box(x-17,y,34,2,'#9d452b')
            if i in (2,5,8,11,15):
                box(10,321,308,154,'#282734')
                for y in (360,409,461):
                    box(14,y,302,6,'#edb465')
                    for x in range(35,301,42):
                        dot(x,y-11,17,10,'#c67736');dot(x-3,y-14,12,6,'#ffd78b')
                for x in [16,112,214,305]:box(x,322,6,159,ink)
            if i in (1,4,7,11,13,15):
                box(339,225,137,245,accent)
                for x in range(347,469,30):
                    for y in range(236,402,41):box(x,y,25,35,'#a97c53')
                box(451,311,6,66,'#efc389')
                text(408,437,'WELCOME',16,'#fff5cd')
            for x in [32,200,368]:box(x,122,87,3,'#fff0c6')
        else:
            box(0,0,512,17,ink)
            for x in range(0,512,52):box(x,20,42,54,accent)
            for x in [65,372]:
                box(x,56,76,67,ink);box(x+6,62,64,55,'#956038')
                dot(x+38,87,16,18,'#ffbc6d')
    else:
        # Occupied and unlit rooms, alternating curtains and blinds
        lit=i<28
        c=['#da9b58','#ae673c','#809cb0','#bc8851','#24323f','#132030','#1e252e','#151e29'][i-24]
        box(8,8,496,496,c)
        draw.polygon([(10,10),(502,10),(417,114),(83,114)],fill='#604530' if lit else '#151c29')
        box(84,114,334,300,c)
        if lit:
            lamp(234,131,25)
            box(278,166,116,134,'#482c21');box(287,176,98,110,'#91603a')
            dot(335,228,22,31,'#d8ad74')
            plant(124,425)
            box(130,385,250,90,'#493532');box(144,359,220,42,'#6b4935')
        for x in [18,430]:
            for dx in range(0,67,12):box(x+dx,10,7,490,'#754833' if lit else '#263141')
        for y in range(15,[72,231,130,192][i%4],13):box(12,y,486,7,'#382e2b' if lit else '#0f151e')
        for x in [8,245,483]:box(x,0,19,512,ink)
        box(0,149,512,14,ink);box(0,464,512,48,ink)
    for j in range(2):
        draw.rectangle((j*6,j*6,511-j*6,511-j*6),outline=['#101419','#15191e'][j],width=6)
    atlas.paste(img,((i%8)*512,(i//8)*512))
atlas.save(here/'T_Frontage.png')

