"""Generate a pair of pixel snakes from the public contribution grid, without a token."""
from datetime import date, timedelta
from html.parser import HTMLParser
from pathlib import Path
import sys
from urllib.request import Request, urlopen
from xml.etree import ElementTree

class Calendar(HTMLParser):
    def __init__(self):
        super().__init__()
        self.days = {}

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == 'td' and 'data-date' in a and 'data-level' in a:
            day = date.fromisoformat(a['data-date'])
            level = int(a['data-level'])
            if level not in range(5):
                raise ValueError('Invalid contribution level')
            self.days[day] = level

def load(html):
    cal = Calendar()
    cal.feed(html)
    days = sorted(cal.days)
    if not 365 <= len(days) <= 373 or days[-1]-days[0] != timedelta(len(days)-1):
        raise ValueError('Incomplete public calendar')
    start = days[0] - timedelta((days[0].weekday()+1) % 7)
    return {divmod((d-start).days, 7): cal.days[d] for d in days}, days[-1]

def route(grid):
    # Monotone columns prevent self-intersections. Visit each active cell once.
    cols = max(x for x,y in grid)+1
    pts = [(-1,3)]
    def move(x,y):
        a,b = pts[-1]
        while a != x:
            a += 1
            pts.append((a,b))
        while b != y:
            b += 1 if b < y else -1
            pts.append((a,b))
    for x in range(cols):
        ys = [y for y in range(7) if grid.get((x,y))]
        if ys:
            y = pts[-1][1]
            if abs(y-ys[0]) > abs(y-ys[-1]):
                ys.reverse()
            # Turn in a free column when approaching from between two targets.
            if min(ys)<y<max(ys) and pts[-1][0] < x-1:
                move(x-1,ys[0])
            elif min(ys)<y<max(ys):
                # Walk this column without doubling back by entering at one end.
                # A two-column detour is unnecessary with the preplanned sweep below.
                return sweep(grid,cols)
            move(x,ys[0])
            move(x,ys[-1])
        elif x%9==4 and x<cols-1:
            move(x,1 if x%18==4 else 5)
    move(cols+10,pts[-1][1])
    return pts

def sweep(grid,cols):
    points=[(-1,0)]
    y=0
    for x in range(cols):
        points.append((x,y))
        if any(grid.get((x,j)) for j in range(7) if j!=y):
            target=6-y
            while y!=target:
                y+=1 if y==0 or target==6 else -1
                points.append((x,y))
    return points+[(x,y) for x in range(cols,cols+11)]

FONT = dict(zip("ACEBIKNORSTUVDY0123456789", [
    "0e11111f111111","0f10101010100f","1f10101e10101f","1e11111e11111e",
    "1f04040404041f","11121418141211","11191915131311","0e11111111110e",
    "1e11111e141211","0f10100e01011e","1f040404040404","1111111111110e",
    "11111111110a04","1e11111111111e","11110a04040404","0e11131519110e",
    "040c040404040e","0e11010204081f","1e01010e01011e","02060a121f0202",
    "1f10101e01011e","0e10101e11110e","1f010204080808","0e11110e11110e","0e11110f01010e"]))
def letters(text,x,y,scale,color):
    dots=[]
    for ch in text:
        if ch==' ':
            x+=4*scale
            continue
        for j,row in enumerate(bytes.fromhex(FONT[ch])):
            for i in range(5):
                if row & (16>>i):
                    dots.append(f'M{x+i*scale} {y+j*scale}h{scale}v{scale}h-{scale}z')
        x+=6*scale
    return f'<path fill="{color}" d="{"".join(dots)}"/>'

def render(grid,light,animate):
    width=max(x for x,y in grid)+1
    x0=(960-width*17)//2
    bg,ink,line,accent,trail,levels=(
        ('#eff8ff','#132e5d','#b2d8ed','#007578','#7060cf',['#d6e9f5','#5bd1b7','#11b399','#008675','#005967'])
        if light else
        ('#090d25','#e4f7ff','#334371','#65fce3','#9a87fe',['#1b294c','#346e87','#3cb9c1','#58ebcf','#caff93']))
    pts=route(grid)
    hits={p:i for i,p in enumerate(pts) if grid.get(p)}
    assert len(hits)==sum(bool(v) for v in grid.values())
    assert len(set(pts))==len(pts)
    assert all(abs(a-c)+abs(b-d)==1 for (a,b),(c,d) in zip(pts,pts[1:]))
    steps=len(pts)+17
    secs=round(max(10,steps*.115),2)
    svg=['<svg xmlns="http://www.w3.org/2000/svg" width="960" height="196" viewBox="0 0 960 196" shape-rendering="crispEdges">',
         f'<title>NYXEL · GitHub contributions · {len(hits)} active days</title>',
         f'<path fill="{bg}" d="M0 0H960V196H0Z"/>',
         f'<path fill="{accent}" d="M29 18h6l9 11-9 11h-6l9-11zM42 18h6l9 11-9 11h-6l9-11z"/>',
         letters('CONTRIBUTION SNAKE',74,19,3,ink),
         f'<path stroke="{line}" stroke-width="3" d="M413 29H692"/>',
         letters(f'{len(hits):02} DAYS',713,22,2,ink)]
    for i,c in enumerate(levels):
        svg.append(f'<rect x="{837+i*20}" y="21" width="16" height="16" fill="{c}"/>')
    for (x,y),v in grid.items():
        svg.append(f'<rect x="{x0+x*17}" y="{59+y*17}" width="14" height="14" fill="{levels[v]}">')
        if v and animate:
            t=(hits[x,y]+4)/steps
            svg.append(f'<animate attributeName="fill" calcMode="discrete" values="{levels[v]};{levels[0]};{levels[v]};{levels[v]}" keyTimes="0;{t:.6f};{(steps-5)/steps:.6f};1" dur="{secs}s" repeatCount="indefinite"/>')
        svg.append('</rect>')
    svg.append(f'<clipPath id="grid"><rect x="{x0-2}" y="55" width="{width*17}" height="126"/></clipPath><g clip-path="url(#grid)">')
    def xy(p):
        return f'{x0+17*p[0]+7} {66+17*p[1]}'
    for k in range(8,-1,-1):
        color=ink if not k else accent if k<5 else trail
        r=9 if k==0 else 8 if k<=4 else 7-(k-5)
        svg.append(f'<g transform="translate({xy(pts[max(0, min(16,len(pts)-1)-k)])})">')
        if animate:
            positions=[xy(pts[min(len(pts)-1,max(0,i-k-4))]) for i in range(steps+1)]
            svg.append(f'<animateTransform attributeName="transform" type="translate" values="{";".join(positions)}" dur="{secs}s" repeatCount="indefinite"/>')
        svg.append(f'<rect x="{-r}" y="{-r}" width="{2*r}" height="{2*r}" fill="{color}" stroke="{bg}" stroke-width="2"/>')
        if not k:
            svg.append(f'<path fill="{bg}" d="M1 -6h4v4H1zM1 2h4v4H1z"/><path fill="#ff5578" d="M9 -1h6v2H9z"/>')
        svg.append('</g>')
    svg.append('</g></svg>')
    data=''.join(svg)
    ElementTree.fromstring(data)
    return data

if __name__=='__main__':
    out=Path(sys.argv[1])
    out.mkdir(exist_ok=True,parents=True)
    if len(sys.argv)>2:
        html=Path(sys.argv[2]).read_text('utf8')
    else:
        req=Request('https://github.com/users/tunbddy/contributions',headers={'User-Agent':'NYXEL-profile-calendar'})
        with urlopen(req,timeout=25) as response:
            html=response.read().decode()
    grid,last=load(html)
    print('Calendar through',last,'active days',sum(bool(v) for v in grid.values()))
    for theme in ['light','dark']:
        for animated in [False,True]:
            name=theme+('' if animated else '-still')+'.svg'
            (out/name).write_text(render(grid,theme=='light',animated),encoding='utf8')
