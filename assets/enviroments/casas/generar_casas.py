#!/usr/bin/env python3
"""
Generador procedural de casas al estilo Inmost (pixel art, paleta azul-grisacea).
Cada casa se dibuja en un lienzo INDEXADO (0-7 = tonos de la paleta, 8-9 = luz de ventanas)
y luego se renderiza con distintas paletas/profundidades:
   frente  -> siluetas oscuras (para poner DELANTE del jugador)
   medio   -> detalle completo (capa del jugador)
   fondo   -> palida y de bajo contraste (para poner DETRAS, con niebla)
Uso:   python generar_casas.py [carpeta_salida] [variantes_por_arquetipo] [paleta]
Paletas: base, oscuro, claro, musgo, ascua, violeta
"""
import numpy as np, math, random, os, sys
from PIL import Image

PALS={
'base':[(0x0f,0x17,0x22),(0x1b,0x26,0x36),(0x2a,0x3a,0x50),(0x3d,0x52,0x6b),(0x56,0x6f,0x8a),(0x7a,0x93,0xad),(0xa3,0xba,0xcf),(0xd4,0xe4,0xf0)],
'oscuro':[(0x08,0x0d,0x15),(0x11,0x19,0x25),(0x1b,0x26,0x36),(0x2a,0x3a,0x50),(0x3d,0x52,0x6b),(0x56,0x6f,0x8a),(0x7a,0x93,0xad),(0xa3,0xba,0xcf)],
'claro':[(0x1b,0x26,0x36),(0x2a,0x3a,0x50),(0x3d,0x52,0x6b),(0x56,0x6f,0x8a),(0x7a,0x93,0xad),(0xa3,0xba,0xcf),(0xd4,0xe4,0xf0),(0xee,0xf6,0xfb)],
'musgo':[(0x0e,0x18,0x16),(0x19,0x28,0x24),(0x28,0x3e,0x38),(0x3b,0x58,0x4e),(0x55,0x76,0x68),(0x78,0x98,0x86),(0xa3,0xbc,0xa6),(0xd2,0xe4,0xd0)],
'ascua':[(0x18,0x12,0x14),(0x2a,0x1e,0x22),(0x44,0x30,0x34),(0x62,0x46,0x46),(0x85,0x62,0x5a),(0xa8,0x84,0x74),(0xcb,0xaa,0x96),(0xee,0xd8,0xc6)],
'violeta':[(0x14,0x10,0x1e),(0x22,0x1c,0x32),(0x37,0x2e,0x4c),(0x50,0x45,0x6b),(0x6d,0x60,0x8a),(0x8f,0x82,0xab),(0xb9,0xae,0xcf),(0xe4,0xde,0xf0)]}
# tabla de profundidad: indice del lienzo -> indice de paleta
LUTS={'medio':[0,1,2,3,4,5,6,7,6,7],
      'frente':[0,0,1,1,2,2,3,3,6,7],
      'fondo':[3,3,3,4,4,4,5,5,6,7]}
T=255
BAY=[[0,8,2,10],[12,4,14,6],[3,11,1,9],[15,7,13,5]]
def rnd(x,y,s=0): return ((x*73856093)^(y*19349663)^(s*83492791))%100

class Cv:
    def __init__(s,w,h): s.w,s.h=w,h; s.a=np.full((h,w),T,np.uint8)
    def px(s,x,y,i):
        if 0<=x<s.w and 0<=y<s.h: s.a[y,x]=i
    def get(s,x,y): return int(s.a[y,x]) if 0<=x<s.w and 0<=y<s.h else T
    def rect(s,x0,y0,x1,y1,i):
        for y in range(y0,y1):
            for x in range(x0,x1): s.px(x,y,i)
    def trect(s,x0,y0,x1,y1,tex):
        for y in range(y0,y1):
            for x in range(x0,x1): s.px(x,y,tex(x,y))
    def line(s,x0,y0,x1,y1,i):
        n=max(abs(x1-x0),abs(y1-y0),1)
        for k in range(n+1): s.px(round(x0+(x1-x0)*k/n),round(y0+(y1-y0)*k/n),i)
    def poly(s,pts,tex):
        ys=[p[1] for p in pts]; xs=[p[0] for p in pts]
        for y in range(int(min(ys)),int(max(ys))+1):
            for x in range(int(min(xs)),int(max(xs))+1):
                if inside(pts,x+.5,y+.5): s.px(x,y,tex(x,y) if callable(tex) else tex)
    def shade(s,x0,y0,x1,y1,d,fn=None):
        for y in range(y0,y1):
            for x in range(x0,x1):
                i=s.get(x,y)
                if i<8 and (fn is None or fn(x,y)): s.px(x,y,max(0,min(7,i+d)))
    def clear(s,x,y): 
        if 0<=x<s.w and 0<=y<s.h: s.a[y,x]=T
def inside(pts,x,y):
    c=False; n=len(pts); j=n-1
    for i in range(n):
        xi,yi=pts[i];xj,yj=pts[j]
        if (yi>y)!=(yj>y) and x<(xj-xi)*(y-yi)/(yj-yi+1e-9)+xi: c=not c
        j=i
    return c

# ---------------- texturas ----------------
def t_brick(seed,ramp=(1,2,3,4),mortar=0,bh=4,bw=8,ox=0,oy=0):
    def f(x,y):
        yy=y-oy;k=yy//bh;r=yy%bh;xx=x+(bw//2)*(k%2)+ox;j=xx%bw;ib=xx//bw
        if r==bh-1 or j==bw-1: return mortar
        n=rnd(ib,k,seed);ci=1 if 25<=n<=75 else (0 if n<25 else 2)
        if r==0: ci+=1
        elif r==bh-2: ci-=1
        if j==0: ci+=1
        if rnd(x,y,seed+7)<5: ci+=1 if rnd(x,y,3)<50 else -1
        return ramp[max(0,min(3,ci))]
    return f
_rows={}
def t_stone(seed,ramp=(1,2,3,4),oy=0):
    def bounds(k):
        key=(seed,k)
        if key not in _rows:
            xs=[];x=-rnd(k,1,seed)%9
            while x<900: x+=5+rnd(len(xs),k,seed)%7; xs.append(x)
            _rows[key]=xs
        return _rows[key]
    def f(x,y):
        yy=y-oy;k=yy//5;r=yy%5;b=bounds(k)
        if r==4: return 0
        for i,bx in enumerate(b):
            if x<bx:
                if x==bx-1: return 0
                ci=1 if 30<=rnd(i,k,seed+2)<=70 else (0 if rnd(i,k,seed+2)<30 else 2)
                if r==0: ci+=1
                if i>0 and x==b[i-1]: ci+=1
                if rnd(x,y,seed+5)<6: ci+=1
                return ramp[max(0,min(3,ci))]
        return ramp[1]
    return f
def t_plaster(seed,base=5):
    def f(x,y):
        v=rnd(x,y,seed)
        if v<9: return base-1
        if v>97: return min(7,base+1)
        if rnd(x//3,y//2,seed+1)<8 and (x+y)%2==0: return base-1
        return base
    return f
def t_planks(seed,w=4):
    def f(x,y):
        j=x%w
        if j==w-1: return 1
        if (y+(x//w)*7)%22==0: return 1
        if rnd(x//w,y//5,seed)<5 and j==1 and y%5==2: return 1
        return 3 if j==0 else 2
    return f
def t_shingle(seed,ramp=(1,2,3,4),bh=4,bw=8):
    def f(x,y):
        k=y//bh;r=y%bh;xx=x+(bw//2)*(k%2);j=xx%bw;ib=xx//bw
        if r==bh-1: return ramp[0]
        if j==bw-1 and r<2: return ramp[0]
        n=rnd(ib,k,seed);ci=1 if 25<=n<=75 else (0 if n<25 else 2)
        if r==0: ci+=1
        if j==0: ci+=1
        return ramp[max(0,min(3,ci))]
    return f
def t_slate(seed,ramp=(1,2,3,4)):
    def f(x,y):
        bh,bw=5,6;k=y//bh;r=y%bh;xx=x+3*(k%2);j=xx%bw;ib=xx//bw
        if r==bh-1 or j==bw-1: return 0
        n=rnd(ib,k,seed);ci=0 if n<35 else (1 if n<75 else 2)
        if r==0: ci+=1
        return ramp[min(3,ci)]
    return f
def t_thatch(seed):
    def f(x,y):
        v=rnd(x,y//3,seed)
        if (x*2+y)%7==0 and rnd(x,y,seed+1)<65: return 2
        return 3 if v<45 else (4 if v<88 else 5)
    return f
WALLS={'ladrillo':lambda s:t_brick(s),'piedra':lambda s:t_stone(s),
 'sillar':lambda s:t_brick(s,(2,3,4,5),1,8,16),'ladrillo_claro':lambda s:t_brick(s,(2,3,4,5),1),
 'entramado':lambda s:t_plaster(s),'madera':lambda s:t_planks(s),'piedra_clara':lambda s:t_stone(s,(2,3,4,5))}
ROOFS={'teja':lambda s:t_shingle(s),'teja_clara':lambda s:t_shingle(s,(2,3,4,5)),'pizarra':lambda s:t_slate(s),
 'paja':lambda s:t_thatch(s)}

# ---------------- piezas ----------------
def shadow_under(cv,x0,x1,y,n=5):
    cv.shade(x0,y,x1,y+n,-1,lambda x,yy: BAY[yy%4][x%4]/16<1-(yy-y)/n)
def body(cv,x0,x1,G,floors,fh,mat,seed,jetty=0,ph=5,floor_mats=None,rng=None):
    cv.trect(x0-1,G-ph,x1+1,G,t_stone(seed+9,(2,3,4,4),G-ph))
    for x in range(x0-1,x1+1): cv.px(x,G-ph,5)
    info=[];yb=G-ph
    for i in range(floors):
        ytop=yb-fh;xa=x0-(jetty if i>=1 else 0);xb=x1+(jetty if i>=1 else 0)
        mt=floor_mats[i] if floor_mats else mat
        cv.trect(xa,ytop,xb,yb,WALLS[mt](seed+i*3)) 
        if mt=='entramado':
            for xp in [xa]+list(range(xa+14,xb-6,14))+[xb-3]:
                cv.rect(xp,ytop,xp+3,yb,2); 
                for y in range(ytop,yb): cv.px(xp,y,3)
            cv.rect(xa,ytop,xb,ytop+3,2);cv.rect(xa,yb-3,xb,yb,2)
            for x in range(xa,xb): cv.px(x,ytop,3)
            pts=[xa]+list(range(xa+14,xb-6,14))+[xb-3]
            for k in range(len(pts)-1):
                a,b=pts[k]+3,pts[k+1]
                if (k+i)%2==0: cv.line(a,ytop+3,b,yb-3,2);cv.line(a,ytop+4,b,yb-2,3) if False else None
                else: cv.line(a,yb-3,b,ytop+3,2)
        elif mt=='madera':
            cv.rect(xa,ytop,xa+2,yb,2);cv.rect(xb-2,ytop,xb,yb,2)
            for y in range(ytop,yb): cv.px(xa,y,3)
        else:
            for k in range(fh//5):
                w=6 if k%2==0 else 4
                for xx0,dx in((xa,1),(xb-w,1)):
                    for y in range(ytop+k*5,ytop+k*5+4):
                        for x in range(xx0,xx0+w): cv.px(x,y,4 if y>ytop+k*5 else 5)
                    for y in range(ytop+k*5,ytop+k*5+5): cv.px(xx0+w-1,y,1)
                    for x in range(xx0,xx0+w): cv.px(x,ytop+k*5+4,1)
        if i>=1:
            cv.rect(xa,yb-2,xb,yb+1,2)
            for x in range(xa,xb): cv.px(x,yb-2,3)
            for d in range(jetty+3):
                for k in range(max(0,jetty+2-d)): cv.px(xa+d,yb+1+k,2);cv.px(xb-1-d,yb+1+k,2)
            shadow_under(cv,x0,x1,yb+1,5)
        cv.shade(xb-3,ytop,xb,yb,-1,lambda x,y:(x+y)%2==0)
        info.append((xa,xb,ytop,yb)); yb=ytop
    return info,yb

def roof_gable(cv,x0,x1,yb,rh,ov,rtex,wall_tex=None,timber=False):
    L,R=x0-ov,x1+ov;cx=(L+R)//2
    def ry(x): return yb-((x-L)*rh/(cx-L) if x<=cx else (R-x)*rh/(R-cx))
    if wall_tex:
        cv.poly([(L+ov,yb),(cx,yb-rh+3),(R-ov,yb)],wall_tex)
        if timber:
            cv.line(cx,yb,cx,yb-rh+4,2);cv.line(cx-1,yb,cx-1,yb-rh+4,3)
            cv.line(cx,yb-rh//2,cx-(x1-x0)//3,yb-1,2);cv.line(cx,yb-rh//2,cx+(x1-x0)//3,yb-1,2)
        t=3
        for x in range(L,R+1):
            y=int(ry(x))
            for k in range(t+1): cv.px(x,y+k,rtex(x,y+k))
            cv.px(x,y,5 if x<cx else 4)
            cv.px(x,y+t+1,0)
    else:
        cv.poly([(L,yb),(cx,yb-rh),(R,yb)],rtex)
        for x in range(L,R+1):
            y=int(ry(x)); cv.px(x,y,6 if x<cx else 4); cv.px(x,y+1,5 if x<cx else 3)
        cv.rect(cx-1,yb-rh-1,cx+2,yb-rh+1,5)
    cv.rect(L,yb,R+1,yb+2,2)
    for x in range(L,R+1): cv.px(x,yb,3);cv.px(x,yb+2,0)
    shadow_under(cv,x0,x1,yb+3,5)
    return ry,cx
def roof_hip(cv,x0,x1,yb,rh,ov,rtex):
    L,R=x0-ov,x1+ov;s=int(rh*1.1)
    cv.poly([(L,yb),(L+s,yb-rh),(R-s,yb-rh),(R,yb)],rtex)
    for y in range(yb-rh,yb+1):
        xl=L+int((yb-y)*0+ (yb-y)*0)
    for t in range(rh+1):
        xl=L+int(t*s/rh);xr=R-int(t*s/rh);y=yb-t
        cv.px(xl,y,6);cv.px(xl+1,y,5);cv.px(xr,y,3);cv.px(xr-1,y,2)
    cv.rect(L+s-1,yb-rh-1,R-s+2,yb-rh+2,5)
    for x in range(L+s-1,R-s+2): cv.px(x,yb-rh+1,3)
    cv.rect(L,yb,R+1,yb+2,2)
    for x in range(L,R+1): cv.px(x,yb,3);cv.px(x,yb+2,0)
    shadow_under(cv,x0,x1,yb+3,5)
    def ry(x):
        if x<L+s: return yb-max(0,(x-L)*rh/max(1,s))
        if x>R-s: return yb-max(0,(R-x)*rh/max(1,s))
        return yb-rh
    return ry,(L+R)//2
def roof_flat(cv,x0,x1,yb,hp,mat_tex,crenel=True):
    cv.trect(x0-1,yb-hp,x1+1,yb,mat_tex)
    cv.rect(x0-2,yb-hp,x1+2,yb-hp+3,4)
    for x in range(x0-2,x1+2): cv.px(x,yb-hp,6);cv.px(x,yb-hp+1,5);cv.px(x,yb-hp+3,0)
    if crenel:
        for x in range(x0-2+4,x1+2-3,10):
            for y in range(yb-hp,yb-hp+3):
                for xx in range(x,x+4): cv.clear(xx,y)
            for xx in range(x,x+4): cv.px(xx,yb-hp+3,0)
    shadow_under(cv,x0,x1,yb+1,4)
    return (lambda x: yb-hp),(x0+x1)//2
def roof_lean(cv,x0,x1,yb,rh,ov,rtex,high_left=True):
    L,R=x0-ov,x1+ov
    pts=[(L,yb),(L,yb-rh),(R,yb-3),(R,yb)] if high_left else [(L,yb),(L,yb-3),(R,yb-rh),(R,yb)]
    cv.poly(pts,rtex)
    for x in range(L,R+1):
        t=(x-L)/(R-L); y=int((yb-rh)+(rh-3)*t) if high_left else int((yb-3)-(rh-3)*t)
        cv.px(x,y,6);cv.px(x,y+1,5)
    cv.rect(L,yb,R+1,yb+2,2)
    for x in range(L,R+1): cv.px(x,yb,3);cv.px(x,yb+2,0)
    shadow_under(cv,x0,x1,yb+3,5)
    def ry(x):
        t=(x-L)/(R-L); return (yb-rh)+(rh-3)*t if high_left else (yb-3)-(rh-3)*t
    return ry,(L+R)//2
def roof_cone(cv,x0,x1,yb,rh,ov,rtex):
    L,R=x0-ov,x1+ov;cx=(L+R)//2
    cv.poly([(L,yb),(cx,yb-rh),(R,yb)],rtex)
    for t in range(rh+1):
        xl=L+int(t*(cx-L)/rh);xr=R-int(t*(R-cx)/rh);y=yb-t
        cv.px(xl,y,6);cv.px(xl+1,y,5);cv.px(xr,y,3)
    cv.line(cx,yb-rh,cx,yb-rh-5,5);cv.px(cx,yb-rh-6,6);cv.px(cx+1,yb-rh-5,4)
    cv.rect(L,yb,R+1,yb+2,2)
    for x in range(L,R+1): cv.px(x,yb,3);cv.px(x,yb+2,0)
    shadow_under(cv,x0,x1,yb+3,5)
    return (lambda x: yb-max(0,(x-L)*rh/(cx-L)) if x<cx else yb-max(0,(R-x)*rh/(R-cx))),cx
def roof_mansard(cv,x0,x1,yb,rh1,rh2,ov,rtex):
    L,R=x0-ov,x1+ov;s1=4;s2=int(rh2*1.0)
    cv.poly([(L,yb),(L+s1,yb-rh1),(R-s1,yb-rh1),(R,yb)],rtex)
    cv.poly([(L+s1,yb-rh1),(L+s1+s2,yb-rh1-rh2),(R-s1-s2,yb-rh1-rh2),(R-s1,yb-rh1)],lambda x,y:rtex(x,y+2))
    for t in range(rh1+1): cv.px(L+int(t*s1/rh1),yb-t,6);cv.px(R-int(t*s1/rh1),yb-t,3)
    for t in range(rh2+1): cv.px(L+s1+int(t*s2/rh2),yb-rh1-t,6);cv.px(R-s1-int(t*s2/rh2),yb-rh1-t,3)
    for x in range(L+s1,R-s1+1): cv.px(x,yb-rh1,5);cv.px(x,yb-rh1+1,1)
    cv.rect(L+s1+s2-1,yb-rh1-rh2-1,R-s1-s2+2,yb-rh1-rh2+2,5)
    cv.rect(L,yb,R+1,yb+2,2)
    for x in range(L,R+1): cv.px(x,yb,3);cv.px(x,yb+2,0)
    shadow_under(cv,x0,x1,yb+3,5)
    def ry(x):
        if x<L+s1: return yb-max(0,(x-L)*rh1/s1)
        if x>R-s1: return yb-max(0,(R-x)*rh1/s1)
        if x<L+s1+s2: return yb-rh1-(x-L-s1)*rh2/s2
        if x>R-s1-s2: return yb-rh1-(R-s1-x)*rh2/s2
        return yb-rh1-rh2
    return ry,(L+R)//2
def dormer(cv,cx,y_floor,w,rtex,lit=False,seed=0):
    h=9
    cv.rect(cx-w//2,y_floor-h,cx+w//2+1,y_floor,2)
    window(cv,cx-w//2+2,y_floor-h+1,w-3,h-3,'rect',lit,False,'ok' if lit else 'ok',seed,sill=False)
    L,R=cx-w//2-2,cx+w//2+3
    cv.poly([(L,y_floor-h),(cx,y_floor-h-7),(R,y_floor-h)],rtex)
    for x in range(L,R+1):
        yy=y_floor-h-int(7*(1-abs(x-cx)/(R-cx+.01)))
        cv.px(x,yy,6 if x<cx else 4)
    cv.rect(L,y_floor-h,R+1,y_floor-h+1,0)
def chimney(cv,x,w,top,roof_y,seed,smoke=False):
    base=int(max(roof_y(x),roof_y(x+w)))+2
    cv.trect(x,top,x+w,base,t_brick(seed,(1,2,3,4),0,4,w if w<8 else 8))
    cv.shade(x+w-2,top,x+w,base,-1)
    cv.rect(x-1,top-2,x+w+1,top+1,4)
    for xx in range(x-1,x+w+1): cv.px(xx,top-2,6);cv.px(xx,top,1)
    cv.rect(x+1,top-3,x+w-1,top-2,0)
    if smoke:
        for k,(dx,dy,r) in enumerate([(0,-7,2),(1,-12,3),(-1,-18,4),(1,-25,5)]):
            for yy in range(-r,r+1):
                for xx in range(-r-1,r+2):
                    if (xx/(r+1))**2+(yy/r)**2<=1 and BAY[(top+dy+yy)%4][(x+w//2+dx+xx)%4]/16<0.75-k*0.12:
                        cv.px(x+w//2+dx+xx,top+dy+yy,5 if xx<=0 else 4)
def weathervane(cv,cx,y):
    cv.line(cx,y,cx,y-9,4);cv.line(cx-4,y-8,cx+4,y-8,5);cv.px(cx+5,y-8,6);cv.px(cx+4,y-9,5);cv.px(cx+4,y-7,5);cv.px(cx,y-10,6)

def window(cv,x,y,w,h,kind='rect',lit=False,shut=False,state='ok',seed=0,sill=True):
    def ins(px,py):
        if px<x or px>=x+w or py<y or py>=y+h: return False
        if kind=='arco':
            r=w/2
            return True if py>=y+r else (px+.5-(x+r))**2+(py+.5-(y+r))**2<=r*r+.3
        if kind=='gotica':
            ph=w*0.9; hw=(w/2)*min(1,(py-y+1)/ph)**0.55
            return abs(px+.5-(x+w/2))<=hw+.3
        if kind=='redonda': return (px+.5-(x+w/2))**2+(py+.5-(y+h/2))**2<=(w/2)**2+.3
        return True
    for py in range(y-2,y+h+2):
        for px in range(x-2,x+w+2):
            if ins(px,py):
                continue
            if any(ins(px+dx,py+dy) for dx,dy in((1,0),(-1,0),(0,1),(0,-1))):
                cv.px(px,py,5 if (ins(px+1,py) or ins(px,py+1)) else 2)
    cx,cy=x+w/2,y+h/2
    for py in range(y,y+h):
        for px in range(x,x+w):
            if not ins(px,py): continue
            if state=='tapiada': c=0
            elif lit:
                d=max(abs(px+.5-cx)/(w/2),abs(py+.5-cy)/(h/2))
                c=9 if d<0.55 else 8
            else:
                c=1 if (py-y)<h*0.5 and BAY[py%4][px%4]/16<0.5 else 0
            cv.px(px,py,c)
    if state in('ok','rota'):
        mc=3 if lit else 2
        if h>=7:
            for py in range(y,y+h):
                if ins(x+w//2,py): cv.px(x+w//2,py,mc)
        if h>=10 and kind!='redonda':
            for px in range(x,x+w):
                if ins(px,y+h//2): cv.px(px,y+h//2,mc)
    if state=='rota':
        for k in range(0,w*h//4):
            px=x+rnd(k,1,seed)%w;py=y+rnd(k,2,seed)%h
            if ins(px,py) and (px-x)+(py-y)>w//2: cv.px(px,py,0)
        for k in range(3):
            px=x+rnd(k,5,seed)%w;py=y+rnd(k,6,seed)%h
            if ins(px,py): cv.px(px,py,8 if lit else 4)
    if state=='tapiada':
        for yy in (y+h//4,y+h*3//5):
            for px in range(x-1,x+w+1): cv.px(px,yy,3);cv.px(px,yy+1,2);cv.px(px,yy+2,1)
        cv.line(x-1,y+h-1,x+w,y+1,3);cv.line(x-1,y+h,x+w,y+2,2)
        for (px,py) in((x,y+h//4),(x+w-1,y+h//4),(x,y+h*3//5),(x+w-1,y+h*3//5)): cv.px(px,py,6)
    if sill:
        cv.rect(x-1,y+h,x+w+1,y+h+2,4)
        for px in range(x-1,x+w+1): cv.px(px,y+h,5);cv.px(px,y+h+1,2)
    if shut:
        sw=max(2,w//3)
        for sx in (x-sw-1,x+w+1):
            cv.rect(sx,y-1,sx+sw,y+h+1,2)
            for py in range(y,y+h+1,2):
                for px in range(sx,sx+sw): cv.px(px,py,1)
            for py in range(y-1,y+h+1): cv.px(sx,py,3)
    if lit:
        r=w//2+6
        for py in range(int(cy-r),int(cy+r)):
            for px in range(int(cx-r*1.2),int(cx+r*1.2)):
                if ins(px,py): continue
                d=math.hypot((px+.5-cx)/1.2,py+.5-cy)
                i=cv.get(px,py)
                if i<8 and d<r and BAY[py%4][px%4]/16<(1-d/r)*0.9: cv.px(px,py,min(7,i+(2 if d<r*0.5 else 1)))

def door(cv,x,y,w,h,kind='arco',seed=0,lit=False):
    def ins(px,py):
        if px<x or px>=x+w or py<y or py>=y+h: return False
        if kind=='recta': return True
        r=w/2
        return True if py>=y+r else (px+.5-(x+r))**2+(py+.5-(y+r))**2<=r*r+.3
    for py in range(y-3,y+h+1):
        for px in range(x-3,x+w+3):
            if ins(px,py): continue
            near=[(dx,dy) for dx in range(-2,3) for dy in range(-2,3) if ins(px+dx,py+dy)]
            if near:
                dm=min(abs(a)+abs(b) for a,b in near)
                if dm<=1: cv.px(px,py,5 if (ins(px+1,py) or ins(px,py+1) or px<x+w//2) else 3)
                elif dm==2 and py<y+h-2: cv.px(px,py,4 if px<x+w//2 else 2)
    for py in range(y,y+h):
        for px in range(x,x+w):
            if ins(px,py):
                j=(px-x)%4
                c=1 if j==3 else (3 if j==0 else 2)
                if kind=='doble' and px in(x+w//2,x+w//2-1): c=0
                cv.px(px,py,c)
    for yy in (y+h//4+1,y+h*3//4-1):
        for px in range(x,x+w):
            if ins(px,yy): cv.px(px,yy,0);cv.px(px,yy+1,4) if px%3 else cv.px(px,yy+1,6)
    cv.px(x+w-3,y+h//2,6);cv.px(x+w-3,y+h//2+1,5)
    if kind=='doble': cv.px(x+w//2-3,y+h//2,6)
    cv.rect(x-3,y+h,x+w+3,y+h+2,4)
    for px in range(x-3,x+w+3): cv.px(px,y+h,5);cv.px(px,y+h+1,2)
def lantern(cv,x,y,wall_side=1):
    cv.line(x,y-2,x+wall_side*4,y-2,2);cv.px(x,y-1,2) 
    lx=x+wall_side*4
    cv.rect(lx-1,y-1,lx+2,y+4,2);cv.rect(lx,y,lx+1,y+3,9);cv.px(lx-1,y-2,4);cv.px(lx,y-2,4);cv.px(lx+1,y-2,4)
    cx,cy=lx+.5,y+1.5
    for py in range(y-9,y+12):
        for px in range(lx-10,lx+11):
            d=math.hypot(px-cx,py-cy);i=cv.get(px,py)
            if i<8 and d<9 and BAY[py%4][px%4]/16<(1-d/9)*0.9: cv.px(px,py,min(7,i+(2 if d<4 else 1)))
def hanging_sign(cv,x,y,side=1):
    for k in range(11): cv.px(x+side*k,y,2);cv.px(x+side*k,y-1,3)
    cv.line(x,y+5,x+side*6,y,3)
    for xx in (x+side*2,x+side*8):
        cv.px(xx,y+1,4);cv.px(xx,y+2,3);cv.px(xx,y+3,4)
    x0=min(x+side*1,x+side*11)
    cv.rect(x0,y+4,x0+10,y+12,3)
    for xx in range(x0,x0+10): cv.px(xx,y+4,1);cv.px(xx,y+11,1)
    for yy in range(y+4,y+12): cv.px(x0,yy,1);cv.px(x0+9,yy,1)
    cv.rect(x0+3,y+6,x0+6,y+9,6);cv.px(x0+6,y+7,6);cv.px(x0+7,y+7,5);cv.px(x0+7,y+8,5);cv.px(x0+3,y+6,7)
def balcony(cv,x0,x1,y,posts=True):
    cv.rect(x0,y,x1,y+3,3)
    for x in range(x0,x1): cv.px(x,y,6);cv.px(x,y+1,4);cv.px(x,y+2,1)
    for x in range(x0,x1+1,3 if posts else 99):
        for yy in range(y-6,y): cv.px(x,yy,4)
    for x in range(x0,x1): cv.px(x,y-7,6);cv.px(x,y-6,4)
    for yy in range(y-7,y): cv.px(x0,yy,6);cv.px(x1-1,yy,6)
    for k in range(5): cv.px(x0+k,y+3+k,2);cv.px(x1-1-k,y+3+k,2)
def outside_stairs(cv,x_wall,G,y_floor,side=1,steps_w=4,rise=4):
    n=max(1,(G-y_floor)//rise)
    for k in range(n):
        top=y_floor+k*rise
        xa=x_wall+side*k*steps_w if side>0 else x_wall-(k+1)*steps_w
        xb=xa+steps_w
        for x in range(xa,xb):
            for y in range(top,G): cv.px(x,y,3 if (y-top)%4 else 1)
            cv.px(x,top,6);cv.px(x,top+1,5)
        for y in range(top,G): cv.px(xb-1 if side>0 else xa,y,1)
    for k in range(n*steps_w+1):
        xx=x_wall+side*k if side>0 else x_wall-k
        yy=y_floor+k*rise//steps_w
        cv.px(xx,yy-6,5);cv.px(xx,yy-7,6)
        if k%4==0:
            for q in range(5): cv.px(xx,yy-6+q,4)
def vines(cv,x,yb,length,seed,spread=2):
    rng=random.Random(seed);xx=x;y=yb
    for k in range(length):
        xx+=rng.choice([-1,0,0,1]) if rng.random()<.6 else 0
        if cv.get(xx,y)<8: cv.px(xx,y,3)
        if cv.get(xx+1,y)<8: cv.px(xx+1,y,1)
        if k%3==2:
            d=rng.choice([-1,1])
            for q in (2,3):
                if cv.get(xx+d*q,y-1)<8: cv.px(xx+d*q,y-1,4 if q==2 else 3)
            if cv.get(xx+d*2,y)<8: cv.px(xx+d*2,y,2)
        y-=1
def cracks(cv,x,y,L,seed):
    rng=random.Random(seed);xx=x
    for k in range(L):
        if cv.get(xx,y+k)<8: cv.px(xx,y+k,0)
        xx+=rng.choice([-1,0,0,1])
def moss_base(cv,x0,x1,G,seed):
    for x in range(x0,x1):
        h=rnd(x//2,1,seed)%4
        if rnd(x,2,seed)<55:
            for k in range(h+1):
                if cv.get(x,G-5-k)<8: cv.px(x,G-5-k,3 if k<h else 4)
def cobweb_corner(cv,x,y,side=1,r=9):
    for a in range(0,91,15):
        t=math.radians(a); cv.line(x,y,x+side*round(r*math.cos(t)),y+round(r*math.sin(t)),5)
    for R in (3,6,9):
        for a in range(0,91,10):
            t=math.radians(a); xx=x+side*round(R*math.cos(t));yy=y+round(R*math.sin(t))
            if cv.get(xx,yy)<8: cv.px(xx,yy,4)
def barrel(cv,x,G):
    for y in range(G-11,G):
        for xx in range(x,x+9):
            hw=4+(1 if 3<=G-y<=8 else 0)
            if abs(xx-(x+4))<=hw-(0 if hw==5 else 0)-(1 if xx-(x+4)==hw else 0):
                k=(xx-x)/8;cv.px(xx,y,5 if k<.2 else (4 if k<.5 else (3 if k<.8 else 2)))
    for xx in range(x,x+9): cv.px(xx,G-11,5);
    for y in (G-8,G-3):
        for xx in range(x-1,x+10):
            if cv.get(xx,y)<8: cv.px(xx,y,1)
def crate(cv,x,G,s=10):
    cv.rect(x,G-s,x+s,G,3)
    for xx in range(x,x+s): cv.px(xx,G-s,5);cv.px(xx,G-1,1)
    for yy in range(G-s,G): cv.px(x,yy,5);cv.px(x+s-1,yy,1)
    cv.line(x+1,G-s+1,x+s-2,G-2,2);cv.line(x+s-2,G-s+1,x+1,G-2,2)
def sacks(cv,x,G):
    for (cx,cy,rx,ry,c) in((x+4,G-4,5,4,(1,3,4,5)),(x+11,G-3,4,3,(1,2,3,4)),(x+8,G-9,3,3,(1,3,4,5))):
        for y in range(cy-ry,cy+ry+1):
            for xx in range(cx-rx,cx+rx+1):
                d=((xx-cx)/rx)**2+((y-cy)/ry)**2
                if d<=1:
                    i=c[2]
                    if d>.65: i=c[1]
                    if xx<cx and y<cy and d<.5: i=c[3]
                    if d>.85: i=c[0]
                    cv.px(xx,y,i)
def woodpile(cv,x,G,w=14):
    for row in range(3):
        for k in range(w//4):
            cx=x+2+k*4+(2 if row%2 else 0);cy=G-2-row*4
            for yy in range(cy-2,cy+2):
                for xx in range(cx-2,cx+2):
                    d=math.hypot(xx-cx+.5,yy-cy+.5)
                    if d<=2.1: cv.px(xx,yy,4 if d>1.2 else 5)
            cv.px(cx,cy,2)
def awning(cv,cx,y,w,rtex):
    L,R=cx-w//2-3,cx+w//2+3
    cv.poly([(L,y),(L+3,y-5),(R-3,y-5),(R,y)],rtex)
    for x in range(L,R+1): cv.px(x,y,2);cv.px(x,y+1,0)
    for xx in (cx-w//2-1,cx+w//2): 
        for yy in range(y+1,y+22): cv.px(xx,yy,3);cv.px(xx+1,yy,1)
def rubble(cv,x0,x1,G,seed):
    rng=random.Random(seed)
    for k in range((x1-x0)//2):
        cx=rng.randint(x0,x1);cy=G-rng.randint(0,3);r=rng.randint(1,3)
        for yy in range(-r,r+1):
            for xx in range(-r,r+1):
                if xx*xx+yy*yy<=r*r+1: cv.px(cx+xx,cy+yy,4 if (xx+yy)<0 else (3 if r>1 else 2))
def ragged_top(cv,x0,x1,ytop,seed,amp=8):
    for x in range(x0,x1):
        h=int(amp*((rnd(x//3,1,seed)/100)**1.4))
        for y in range(ytop-2,ytop+h): cv.clear(x,y)
        cv.px(x,ytop+h,4)
def timber_holes(cv,rhs,seed):
    pass

# ---------------- ayudantes de composicion ----------------
def layout(cv,rng,info,seed,G,door_x=None,door_w=0,styles=('rect',),lit_p=.25,shut_p=.4,ww=(6,8),wh=(8,11),states=('ok',),skip_floors=()):
    for fi,(xa,xb,ytop,yb) in enumerate(info):
        if fi in skip_floors: continue
        sp=rng.randint(16,20);n=max(1,(xb-xa-6)//sp)
        centers=[xa+(xb-xa)*(k+.5)/n for k in range(n)]
        for c in centers:
            w=rng.randint(*ww);h=rng.randint(*wh);
            if fi==0 and door_x is not None and abs(c-door_x)<door_w/2+w/2+5: continue
            kind=rng.choice(styles); 
            if kind=='redonda': h=w
            if kind=='rendija': w,h=3,rng.randint(10,14)
            y=ytop+(yb-ytop-h)//2-1
            window(cv,int(c-w/2),y,w,h,kind,rng.random()<lit_p,kind in('rect','arco') and rng.random()<shut_p,rng.choice(states),seed+fi,sill=kind!='rendija')

# ---------------- arquetipos ----------------
MX=26; HC=190
def A_cabana(rng,seed):
    W=rng.randint(38,52);fh=rng.randint(22,26);cv=Cv(W+2*MX,HC);G=HC;x0,x1=MX,MX+W
    info,top=body(cv,x0,x1,G,1,fh,'madera',seed)
    rm=rng.choice(['teja','paja','pizarra']);rt=ROOFS[rm](seed+1)
    rh=rng.randint(16,24);fr=rng.random()<.5
    if fr: ry,cx=roof_gable(cv,x0,x1,top,rh,3,rt,t_planks(seed),False)
    else: ry,cx=roof_gable(cv,x0,x1,top,rh,3,rt)
    dx=rng.choice([x0+W//2,x0+10,x1-10]);dw=rng.choice([9,10]);door(cv,dx-dw//2,G-2-17,dw,17,rng.choice(['recta','arco']),seed)
    layout(cv,rng,info,seed,G,dx,dw+4,('rect',),.3,.6)
    if rng.random()<.7: 
        cxm=rng.choice([x0+6,x1-12]);chimney(cv,cxm,6,top-rh-4,ry,seed,rng.random()<.5)
    if rng.random()<.5: woodpile(cv,x1+2,G,14)
    if rng.random()<.5: barrel(cv,x0-11,G)
    if rng.random()<.4: vines(cv,x0+rng.randint(2,W-4),G-6,rng.randint(10,22),seed)
    if rng.random()<.4: lantern(cv,dx+dw//2+4,G-26,1)
    if rm=='paja' and rng.random()<.5: pass
    return cv
def A_piedra(rng,seed):
    W=rng.randint(54,72);fl=rng.choice([1,2,2]);fh=rng.randint(23,27);cv=Cv(W+2*MX,HC);G=HC;x0,x1=MX,MX+W
    mat=rng.choice(['piedra','ladrillo','piedra_clara','sillar'])
    info,top=body(cv,x0,x1,G,fl,fh,mat,seed)
    rt=ROOFS[rng.choice(['teja','teja_clara','pizarra'])](seed+1);rh=rng.randint(20,28)
    style=rng.choice(['gable','fr','hip'])
    if style=='hip': ry,cx=roof_hip(cv,x0,x1,top,rh-6,3,rt)
    elif style=='fr': ry,cx=roof_gable(cv,x0,x1,top,rh,3,rt,WALLS[mat](seed+2))
    else: ry,cx=roof_gable(cv,x0,x1,top,rh,3,rt)
    if style=='fr' and rng.random()<.8: window(cv,cx-3,top-rh//2-2,6,9,'arco',rng.random()<.5,False,'ok',seed,False)
    dx=rng.choice([x0+W//2,x0+W//3,x1-W//3]);dw=11;door(cv,dx-dw//2,G-2-18,dw,18,rng.choice(['arco','doble']),seed)
    layout(cv,rng,info,seed,G,dx,dw+4,('arco','rect','rect'),.3,.45)
    chimney(cv,rng.choice([x0+8,x1-14]),7,top-rh-5,ry,seed,rng.random()<.4)
    if rng.random()<.5: lantern(cv,dx-dw//2-5,G-26,-1)
    if rng.random()<.6: vines(cv,x0+rng.randint(3,W-5),G-6,rng.randint(14,34),seed)
    if rng.random()<.5: moss_base(cv,x0,x1,G,seed)
    if rng.random()<.4: cracks(cv,x0+rng.randint(6,W-6),top+4,rng.randint(10,18),seed)
    if rng.random()<.4: barrel(cv,x1+2,G)
    if rng.random()<.3: weathervane(cv,cx,top-rh-1)
    return cv
def A_entramado(rng,seed):
    W=rng.randint(50,66);fl=rng.choice([2,2,3]);fh=rng.randint(22,25);j=rng.randint(3,5);cv=Cv(W+2*MX+10,HC);G=HC;x0,x1=MX+5,MX+5+W
    info,top=body(cv,x0,x1,G,fl,fh,'entramado',seed,jetty=j,floor_mats=['piedra']+['entramado']*(fl-1) if rng.random()<.5 else None)
    xa,xb=info[-1][0],info[-1][1]
    rt=ROOFS[rng.choice(['teja','pizarra','teja_clara'])](seed+1);rh=rng.randint(26,36)
    ry,cx=roof_gable(cv,xa,xb,top,rh,3,rt,t_plaster(seed+4),True)
    if rng.random()<.8: window(cv,cx-3,top-rh//2-2,7,9,'rect',rng.random()<.5,rng.random()<.5,'ok',seed,False)
    dx=rng.choice([x0+W//2,x0+W//3,x1-W//3]);dw=10;door(cv,dx-dw//2,G-2-17,dw,17,'recta',seed)
    layout(cv,rng,info,seed,G,dx,dw+4,('rect','rect','arco'),.3,.6,skip_floors=())
    chimney(cv,rng.choice([xa+8,xb-14]),7,top-rh-4,ry,seed,rng.random()<.5)
    if rng.random()<.4: hanging_sign(cv,x1+3 if rng.random()<.5 else x0-3,G-fh-14,1 if rng.random()<.5 else 1)
    if rng.random()<.5: lantern(cv,dx+dw//2+4,G-27,1)
    if rng.random()<.5: crate(cv,x1+2,G,9)
    if rng.random()<.4: barrel(cv,x0-10,G)
    return cv
def A_torre(rng,seed):
    W=rng.randint(26,34);fl=rng.randint(3,5);fh=rng.randint(22,25);cv=Cv(W+2*MX,HC);G=HC;x0,x1=MX,MX+W
    mat=rng.choice(['piedra','sillar','ladrillo','piedra_clara'])
    info,top=body(cv,x0,x1,G,fl,fh,mat,seed)
    kind=rng.choice(['cono','plano','cono'])
    if kind=='cono':
        rt=ROOFS[rng.choice(['teja','pizarra','teja_clara'])](seed+1);ry,cx=roof_cone(cv,x0,x1,top,rng.randint(26,38),4,rt)
    else:
        ry,cx=roof_flat(cv,x0,x1,top,8,WALLS[mat](seed+3),True)
    dw=10;door(cv,(x0+x1)//2-dw//2,G-2-17,dw,17,'arco',seed)
    for fi,(xa,xb,ytop,yb) in enumerate(info):
        if fi==0: continue
        st=rng.choice(['rendija','arco','gotica','redonda']);w=3 if st=='rendija' else 7;h=12 if st=='rendija' else (7 if st=='redonda' else 11)
        window(cv,(xa+xb)//2-w//2,ytop+(yb-ytop-h)//2-1,w,h,st,rng.random()<.45,False,'ok',seed+fi,sill=st!='rendija')
    if fl>=3 and rng.random()<.6:
        fi=rng.randint(1,fl-1);xa,xb,ytop,yb=info[fi];balcony(cv,xb-2,xb+9,yb-1)
    if rng.random()<.6: vines(cv,x0+rng.randint(3,W-4),G-6,rng.randint(20,60),seed)
    if rng.random()<.5: lantern(cv,x1-3,G-30,1)
    if rng.random()<.4: moss_base(cv,x0,x1,G,seed)
    if rng.random()<.4: cracks(cv,x0+rng.randint(5,W-5),info[-1][2]+2,rng.randint(14,24),seed)
    return cv
def A_taberna(rng,seed):
    W=rng.randint(82,100);fh=rng.randint(24,27);j=rng.randint(2,4);cv=Cv(W+2*MX+12,HC);G=HC;x0,x1=MX+6,MX+6+W
    info,top=body(cv,x0,x1,G,2,fh,'entramado',seed,jetty=j,floor_mats=[rng.choice(['piedra','piedra_clara']),'entramado'])
    xa,xb=info[-1][0],info[-1][1]
    rt=ROOFS[rng.choice(['teja','paja','pizarra'])](seed+1);rh=rng.randint(24,32)
    ry,cx=roof_gable(cv,xa,xb,top,rh,4,rt)
    dx=x0+W//2+rng.choice([-10,0,10]);dw=12
    door(cv,dx-dw//2,G-2-18,dw,18,'doble',seed)
    awning(cv,dx,G-2-24,dw+6,ROOFS['teja'](seed+5))
    layout(cv,rng,info,seed,G,dx,dw+12,('rect','arco'),.6,.5)
    chimney(cv,xa+10,7,top-rh-4,ry,seed,True);chimney(cv,xb-17,7,top-rh-3,ry,seed+1,rng.random()<.4)
    hanging_sign(cv,x1+j+3,G-fh*2+4,1) if rng.random()<.5 else hanging_sign(cv,x0-j-3,G-fh*2+4,-1)
    lantern(cv,dx-dw//2-8,G-28,-1);lantern(cv,dx+dw//2+8,G-28,1) if rng.random()<.6 else None
    for k in range(rng.randint(1,3)): barrel(cv,x0-2+k*10 if k<2 else x1-9,G)
    if rng.random()<.5: crate(cv,x1-20,G,9)
    if rng.random()<.4: sacks(cv,x0+8,G)
    return cv
def A_ruina(rng,seed):
    W=rng.randint(50,70);fl=rng.choice([1,2]);fh=rng.randint(24,28);cv=Cv(W+2*MX,HC);G=HC;x0,x1=MX,MX+W
    mat=rng.choice(['piedra','ladrillo','piedra_clara'])
    info,top=body(cv,x0,x1,G,fl,fh,mat,seed)
    xa,xb,ytop,yb=info[-1]
    rt=ROOFS['teja'](seed+1)
    ragged_top(cv,x0,x1,top,seed,10)
    if rng.random()<.7:
        side=rng.choice([0,1]);ry,cx=roof_lean(cv,x0,x0+W//2+4,top+2,rng.randint(14,20),3,rt,high_left=bool(side)) if side==0 else roof_lean(cv,x1-W//2-4,x1,top+2,rng.randint(14,20),3,rt,high_left=False)
        cx0=x0 if side==0 else x1-W//2-4
        for k in range(5): 
            px=rng.randint(cx0,cx0+W//2);py=top-rng.randint(2,12)
            cv.line(px,py,px+rng.randint(-5,5),py+rng.randint(3,9),2)
    layout(cv,rng,info,seed,G,None,0,('arco','rect','gotica'),.1,0,states=('tapiada','rota','tapiada','ok'))
    dx=rng.choice([x0+W//2,x0+W//3]);dw=11;door(cv,dx-dw//2,G-2-18,dw,18,'arco',seed)
    cv.rect(dx-dw//2+1,G-2-17,dx+dw//2,G-2,0) if rng.random()<.5 else None
    for k in range(rng.randint(2,4)): vines(cv,x0+rng.randint(2,W-3),G-6,rng.randint(16,46),seed+k)
    cobweb_corner(cv,x0+1,top+3,1,10) if rng.random()<.7 else cobweb_corner(cv,x1-2,top+3,-1,10)
    cracks(cv,x0+rng.randint(5,W-5),top+4,rng.randint(12,20),seed)
    rubble(cv,x0-8,x1+8,G,seed);moss_base(cv,x0,x1,G,seed)
    return cv
def A_larga(rng,seed):
    W=rng.randint(88,110);fh=rng.randint(24,27);cv=Cv(W+2*MX,HC);G=HC;x0,x1=MX,MX+W
    mat=rng.choice(['piedra','ladrillo','piedra_clara','madera'])
    info,top=body(cv,x0,x1,G,1,fh,mat,seed)
    kind=rng.choice(['flat','lean','hip'])
    rt=ROOFS[rng.choice(['teja','pizarra','paja','teja_clara'])](seed+1)
    if kind=='flat': ry,cx=roof_flat(cv,x0,x1,top,rng.randint(6,10),WALLS[mat if mat!='madera' else 'piedra'](seed+3),True)
    elif kind=='lean': ry,cx=roof_lean(cv,x0,x1,top,rng.randint(14,20),4,rt,rng.random()<.5)
    else: ry,cx=roof_hip(cv,x0,x1,top,rng.randint(16,22),4,rt)
    dx=rng.choice([x0+W//2,x0+W//3,x1-W//3]);dw=rng.choice([11,13]);door(cv,dx-dw//2,G-2-18,dw,18,rng.choice(['doble','arco']),seed)
    layout(cv,rng,info,seed,G,dx,dw+4,('rect','arco'),.35,.5)
    if kind!='flat': 
        for cxm in (x0+12,x1-18): 
            if rng.random()<.7: chimney(cv,cxm,7,top-rng.randint(20,26),ry,seed+cxm,rng.random()<.4)
    else:
        for cxm in (x0+12,x1-18):
            if rng.random()<.6: chimney(cv,cxm,7,top-18,ry,seed+cxm)
    if rng.random()<.5: lantern(cv,dx-dw//2-6,G-27,-1)
    if rng.random()<.5: vines(cv,x0+rng.randint(3,W-4),G-6,rng.randint(10,24),seed)
    if rng.random()<.5: crate(cv,x1+2,G,9)
    if rng.random()<.4: barrel(cv,x0-10,G)
    return cv
def A_capilla(rng,seed):
    W=rng.randint(40,52);fh=rng.randint(40,48);cv=Cv(W+2*MX,HC);G=HC;x0,x1=MX,MX+W
    mat=rng.choice(['piedra','sillar','piedra_clara'])
    info,top=body(cv,x0,x1,G,1,fh,mat,seed)
    rt=ROOFS[rng.choice(['pizarra','teja'])](seed+1);rh=rng.randint(26,32)
    ry,cx=roof_gable(cv,x0,x1,top,rh,3,rt,WALLS[mat](seed+2))
    # cupula campana
    cv.rect(cx-4,top-rh-9,cx+5,top-rh+1,3)
    for yy in range(top-rh-9,top-rh+1): cv.px(cx-4,yy,5);cv.px(cx+4,yy,1)
    for yy in range(top-rh-7,top-rh-1):
        for xx in range(cx-2,cx+3): cv.px(xx,yy,0)
    cv.px(cx,top-rh-5,6);cv.px(cx-1,top-rh-5,5);cv.px(cx+1,top-rh-5,4);cv.px(cx,top-rh-4,5)
    cv.poly([(cx-6,top-rh-9),(cx,top-rh-17),(cx+6,top-rh-9)],ROOFS['pizarra'](seed))
    cv.line(cx,top-rh-17,cx,top-rh-22,5);cv.line(cx-2,top-rh-20,cx+2,top-rh-20,5)
    # rosetón
    ry2=info[0][2]+7
    for yy in range(ry2-6,ry2+7):
        for xx in range(cx-6,cx+7):
            d=math.hypot(xx-cx+.5,yy-ry2+.5)
            if d<=3.6: cv.px(xx,yy,9 if d<2 else 8)
            elif d<=4.8: cv.px(xx,yy,3 if (xx+yy)%2 else 4)
            elif d<=6: cv.px(xx,yy,5 if xx<cx else 2)
    for k in range(-4,5): cv.px(cx+k,ry2,3);cv.px(cx,ry2+k,3)
    dw=12;door(cv,cx-dw//2,G-2-22,dw,22,'doble',seed)
    for xx in (x0-4,x1):
        for t in range(26):
            for q in range(max(0,4-t//6)+3): cv.px(xx+q-(0 if xx<x0 else 0)+(0 if xx>x0 else 0),G-t-1,3 if q<2 else 1) if False else None
    for side,xb in((-1,x0),(1,x1)):
        for t in range(28):
            w=max(1,5-t//6)
            for q in range(w): cv.px(xb+q if side>0 else xb-1-q,G-5-t,4 if q==0 else 2)
    for sx in (x0+8,x1-8):
        window(cv,sx-2,info[0][2]+14,5,13,'gotica',rng.random()<.4,False,'ok',seed,True)
    if rng.random()<.6: vines(cv,x0+rng.randint(3,W-4),G-6,rng.randint(20,50),seed)
    lantern(cv,cx-dw//2-6,G-30,-1);lantern(cv,cx+dw//2+6,G-30,1) if rng.random()<.6 else None
    moss_base(cv,x0,x1,G,seed)
    return cv
def A_balcon(rng,seed):
    W=rng.randint(60,76);fh=rng.randint(24,27);cv=Cv(W+2*MX+14,HC);G=HC;x0,x1=MX+14,MX+14+W
    mat=rng.choice(['entramado','piedra_clara','ladrillo_claro','piedra'])
    info,top=body(cv,x0,x1,G,2,fh,mat,seed,floor_mats=[rng.choice(['piedra','piedra_clara']),mat] if mat=='entramado' else None)
    rt=ROOFS[rng.choice(['teja','teja_clara','pizarra'])](seed+1)
    ry,cx=roof_hip(cv,x0,x1,top,rng.randint(16,22),4,rt)
    xa,xb,yt,yb=info[1]
    bx0=x0+W//2-14;bx1=bx0+28
    side=rng.choice([-1,1])
    dx=x0+W//2;dw=10
    door(cv,dx-dw//2,G-2-17,dw,17,'recta',seed)
    door(cv,dx-dw//2,yb-17,dw,15,'arco',seed+2) if False else None
    window(cv,dx-3,yt+4,7,14,'arco',rng.random()<.6,False,'ok',seed,False)
    balcony(cv,bx0,bx1,yb-1)
    # ventanas laterales
    for (sx) in (x0+9,x1-16):
        window(cv,sx,yt+5,7,10,'rect',rng.random()<.4,rng.random()<.5,'ok',seed,True)
        window(cv,sx,info[0][2]+5,7,10,'rect',rng.random()<.4,rng.random()<.5,'ok',seed+1,True) if abs(sx-dx)>12 else None
    chimney(cv,rng.choice([x0+10,x1-17]),7,top-30,ry,seed,rng.random()<.5)
    if rng.random()<.6: lantern(cv,dx+dw//2+5,G-27,1)
    if rng.random()<.5: vines(cv,x0+rng.randint(3,W-4),G-6,rng.randint(10,26),seed)
    if rng.random()<.4: barrel(cv,x1+2,G)
    return cv
def A_mansion(rng,seed):
    W=rng.randint(70,90);fh=rng.randint(24,27);cv=Cv(W+2*MX+34,HC);G=HC;x0,x1=MX+30,MX+30+W
    mat=rng.choice(['ladrillo','piedra','sillar'])
    info,top=body(cv,x0,x1,G,3,fh,mat,seed)
    rt=ROOFS[rng.choice(['pizarra','teja'])](seed+1);rh1=rng.randint(14,18);rh2=rng.randint(12,16)
    ry,cx=roof_mansard(cv,x0,x1,top,rh1,rh2,4,rt)
    for dxo in rng.choice([(-22,22),(0,),(-16,0,16)]):
        dormer(cv,cx+dxo,top-1,9,ROOFS['pizarra'](seed+3),rng.random()<.4,seed)
    dw=12;dx=x0+W//2
    door(cv,dx-dw//2,G-2-19,dw,19,'doble',seed)
    layout(cv,rng,info,seed,G,dx,dw+8,('gotica','arco','rect'),.3,.2)
    # torre lateral
    tw=22;tx0=x0-tw+2;tx1=x0+2
    tinfo,ttop=body(cv,tx0,tx1,G,4,fh-2,mat,seed+11,ph=5)
    ry2,_=roof_cone(cv,tx0,tx1,ttop,34,3,rt)
    for fi,(xa,xb,ytop,yb) in enumerate(tinfo):
        st=rng.choice(['rendija','arco','gotica']);w=3 if st=='rendija' else 6;h=11
        window(cv,(xa+xb)//2-w//2,ytop+(yb-ytop-h)//2-1,w,h,st,rng.random()<.35,False,'ok',seed+fi,st!='rendija')
    if rng.random()<.6: vines(cv,x1-rng.randint(3,12),G-6,rng.randint(20,50),seed)
    lantern(cv,dx-dw//2-6,G-30,-1);lantern(cv,dx+dw//2+6,G-30,1)
    chimney(cv,x1-14,8,top-rh1-rh2-4,ry,seed,rng.random()<.5)
    cracks(cv,x0+rng.randint(10,W-10),top+3,rng.randint(10,18),seed)
    return cv

ARCH=[('cabana',A_cabana),('piedra',A_piedra),('entramado',A_entramado),('torre',A_torre),('taberna',A_taberna),
      ('ruina',A_ruina),('larga',A_larga),('capilla',A_capilla),('balcon',A_balcon),('mansion',A_mansion)]

def crop(cv):
    ys,xs=np.where(cv.a!=T)
    return cv.a[ys.min():ys.max()+1,xs.min()-0:xs.max()+1] if False else cv.a[ys.min():ys.max()+1,xs.min():xs.max()+1]
def render(idx,pal,lut):
    P=PALS[pal];h,w=idx.shape;out=np.zeros((h,w,4),np.uint8)
    for y in range(h):
        for x in range(w):
            i=idx[y,x]
            if i!=T: out[y,x]=(*P[lut[i]],255)
    return out
def make_house(arch_index,variant,base_seed=1000):
    name,fn=ARCH[arch_index];seed=base_seed+arch_index*97+variant*13
    rng=random.Random(seed);cv=fn(rng,seed);return name,crop(cv)

if __name__=='__main__':
    out=sys.argv[1] if len(sys.argv)>1 else 'casas';nv=int(sys.argv[2]) if len(sys.argv)>2 else 4;pal=sys.argv[3] if len(sys.argv)>3 else 'base'
    for d in LUTS: os.makedirs(f'{out}/{d}',exist_ok=True)
    for ai in range(len(ARCH)):
        for v in range(nv):
            name,idx=make_house(ai,v)
            for d,lut in LUTS.items():
                Image.fromarray(render(idx,pal,lut),'RGBA').save(f'{out}/{d}/{name}_{v+1:02d}.png')
    print('listo')
