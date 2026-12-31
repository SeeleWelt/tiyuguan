"""Scene-specific instance map. Footprints are in a 2 px/unit aligned plan, +Y up."""
from pathlib import Path
import json, hashlib, numpy as np
from PIL import Image

build=Path('build'); dest=Path('web/data');dest.mkdir(parents=True,exist_ok=True)
meta=json.loads((build/'meta.json').read_text())
xyz=np.load(build/'xyz.npy',mmap_mode='r');rgba=np.load(build/'rgba.npy',mmap_mode='r')
angle=.166
rot=np.array([[np.cos(angle),0,-np.sin(angle)],[0,1,0],[np.sin(angle),0,np.cos(angle)]],dtype='f4')
pos=np.einsum('ij,kj->ik',xyz,rot);pos[:,1]+=194
np.save(build/'aligned.npy',pos)
items={};labels=np.zeros(len(pos),'<u2')
# Plan coordinates are tied to the input fingerprint. Direction names refer to this plan.
def classify(rows):
    u,h,v=pos[rows].T;x=u*2+920;y=v*2+680
    red,green,blue=np.moveaxis(rgba[rows,:3].astype('f4'),-1,0)
    turf=(green>red*1.06)&(green>blue*1.025)
    ground=1.1-.0043*u-.0011*v;alt=h-ground
    ids=np.zeros(len(x),'<u2');priority=np.zeros(len(x),'i2')
    def put(group,name,mat,mask,score=10):
        if name not in items:items[name]=dict(id=len(items)+1,group=group,name=name,material=mat)
        ix=mask&(priority<score);ids[ix]=items[name]['id'];priority[ix]=score
    def box(a,b,c,d):return (x>=a)&(y>=b)&(x<c)&(y<d)
    def ellipse(a,b,w,d):return ((x-a)/w)**2+((y-b)/d)**2<=1
    def radius(a,b,straight):return np.hypot(x-a,np.maximum(0,abs(y-b)-straight))
    def region(g,n,m,b,k=20):put(g,n,m,box(*b),k)
    # Main bowl. Roof, stepped seating and the track share projected pixels.
    g='主体育场';dx=x-943;dy=y-704;d=radius(943,704,89)
    bowl=(radius(943,704,38)<205)|ellipse(943,704,235,207)
    put(g,'环形基座与通道','混凝土',bowl&(d>121)&(alt>-.8),27)
    for side,sgn in [('西',-1),('东',1)]:
        canopy=(dx*sgn>116)&(((dx/247)**2+(dy/222)**2)<1.035)&(alt>np.maximum(15,31-.00057*dy**2))
        put(g,side+'侧挑棚与桁架','钢材',canopy,65)
        put(g,side+'看台','混凝土',bowl&(dx*sgn>=abs(dy)*.82)&(d>=126)&(alt>1.05),48)
    for side,sgn in [('北',-1),('南',1)]:
        put(g,side+'弧形看台','混凝土',bowl&(dy*sgn>abs(dx)/.82)&(d>=126)&(alt>1.05),47)
        put(g,('南端显示屏' if sgn>0 else '北端高位构筑物'),'钢材',box(903,450,982,960)&(dy*sgn>193)&(alt>14),64)
    put(g,'主场内场','未定',box(869,599,1019,818)&(alt<5),59)
    put(g,'主场南端平台','钢材',box(902,817,986,852)&(alt<10),62)
    put(g,'主场环形跑道','塑胶',((d<=100)|(box(842,558,878,850)))&(alt<4)&((red>green*1.14)|(d>74)),56)
    put(g,'主场缓冲区','塑胶',(d<131)&(alt<5),42)
    put(g,'主场北端草区','草地',(d<76)&(dy<-102)&turf,58)
    g='训练场';d=radius(542,704,89)
    put(g,'训练场内草坪','草地',box(466,598,616,821)&(abs(h-2.3)<1.6),56)
    put(g,'训练场跑道','塑胶',((d<100)|box(443,558,467,848))&((red>green*1.09)|(d>72))&(alt<4),54)
    put(g,'训练场端区','草地',d<74,47)
    put(g,'训练场缓冲区','塑胶',(d<=122)&(alt<4),46)
    put(g,'训练场外环步道','铺装',radius(535,704,45)<172,23)
    put(g,'训练场环形绿地','草地',(radius(535,704,45)<172)&(turf|(alt>2.6)),28)
    put(g,'训练场西侧活动区','铺装',ellipse(384,700,46,116),32)
    # The two domes have different crowns and entrance layouts.
    for g,cx,cy in [('东北圆馆',1401,365),('东南圆馆',1403,958)]:
        a=x-cx;b=y-cy;r=np.hypot(a,b);north=cy<500
        put(g,g+'环形广场','铺装',ellipse(cx,cy+17,173,201 if north else 157),21)
        put(g,g+'环廊','混凝土',r<(126 if north else 140),34)
        put(g,g+'主体','混凝土',(r<(105 if north else 120))&(alt>1.2),43)
        put(g,g+'穹顶','钢材',(r<(101 if north else 117))&(alt>(13 if north else 11)),50)
        if north:
            put(g,'东北馆跨顶连桥','玻璃',(abs(a)<162)&(abs(b)<13+.00048*a*a)&(alt>8),56)
        else:
            put(g,'东南馆中轴屋面','钢材',(abs(a)<125)&(abs(b)<13)&(alt>9),56)
            put(g,'东南馆中央顶冠','钢材',(r<41)&(alt>20),62)
    g='配套建筑'
    put(g,'北侧梭形场馆','钢材',(abs(x-1210)<116)&(abs(y-191)<48*(1-((x-1210)/115)**2)+4)&(alt>1.2),45)
    put(g,'北侧圆形建筑','混凝土',ellipse(1054,193,29,29),48)
    region(g,'北侧附楼','混凝土',(965,125,1099,199),30)
    for name,limits in [('西北塔楼 A',(264,151,366,244)),('西北塔楼 B',(409,149,531,243))]:
        put(g,name,'混凝土',box(*limits)&(alt>19),59)
    region(g,'西北建筑裙房','混凝土',(218,148,550,315),24)
    region(g,'西侧阶梯高楼','混凝土',(231,262,362,516),40)
    put(g,'西馆蓝色顶面','玻璃',box(247,346,329,428)&(h>70),55)
    for name,b in [('东北红顶配楼',(1572,302,1694,362)),('西南矩形楼',(269,1014,411,1143)),('南侧长廊',(430,1127,609,1174)),('南侧训练馆',(729,1039,851,1143)),('南门西岗亭',(856,1105,898,1154)),('南门东岗亭',(992,1105,1032,1154)),('泳区配楼',(1000,1045,1047,1118))]:region(g,name,'混凝土',b,36)
    g='室外球场'
    for i,(a,b,c,d) in enumerate([(230,827,267,863),(272,827,312,863),(230,865,267,931),(272,865,312,931),(318,866,351,931),*[(229+40*j,932,268+40*j,997) for j in range(5)]]):
        put(g,'红绿球场 %02d'%(i+1),'塑胶',box(a,b,c,d)&(alt<2.2),45)
    for i,(a,b,c,d) in enumerate([(488,992,551,1028),(488,1028,551,1063),(488,1063,551,1101),(551,992,599,1082)]):
        region(g,'蓝橙篮球区 %02d'%(i+1),'塑胶',(a,b,c,d),46)
    for j in range(2):
        for i in range(3):
            a=610+i*38;b=1018+j*86;put(g,'蓝色球场 %02d'%(1+i+j*3),'塑胶',box(a,b,a+26,b+51)&(alt<2.2),52)
    a=x-1005+.16*(y-331);b=y-333-.16*(x-1005)
    for i in range(2):
        for j in range(2):put(g,'北区球场 %02d'%(i*2+j+1),'人工草皮',(a>=-49+i*49)&(a<0+i*49)&(b>=-77+82*j)&(b<5+82*j),48)
    g='泳区与休闲'
    region(g,'室外泳池','水面',(1186,989,1241,1094),48)
    put(g,'异形浅水池','水面',ellipse(1120,1053,49,24)|ellipse(1140,1040,24,16)|ellipse(1079,1064,20,19),47)
    region(g,'泳池平台','铺装',(1043,987,1252,1109),27)
    put(g,'山地步道','铺装',box(436,203,854,485)&(alt>5)&(red>131)&(abs(red-green)<16)&(blue>red*.79),32)
    g='广场设施'
    for j,cy in enumerate([650,678,734,763]):
        for i in range(8):
            cx=1250+28.33*i
            put(g,'广场棕榈 %02d'%(j*8+i+1),'植被',ellipse(cx,cy,12.8,12.8)&(alt>.75),67)
    for i,(cx,cy) in enumerate([(1213,598),(1403,598),(1213,813),(1403,812)]):
        put(g,'广场高杆灯 %02d'%(i+1),'钢材',ellipse(cx,cy,6.5,6.5)&(alt>.7),68)
    g='道路与广场'
    for name,b in [('西侧城市道路',(90,122,201,1280)),('东侧城市道路',(1775,80,1880,1192)),('南侧城市道路',(198,1178,1780,1260)),('北侧周界步道',(201,76,1776,151)),('东北停车场',(1435,120,1699,324)),('东南停车场',(1562,955,1768,1137)),('西入口广场',(200,501,455,808)),('东入口广场',(1532,518,1782,928)),('中心铺装广场',(1178,562,1600,859)),('南入口广场',(868,1014,1024,1182)),('西南球场通道',(209,816,737,1135))]:
        region(g,name,'沥青' if '道路' in name or '停车' in name else '铺装',b,15)
    put(g,'主场环形广场', '铺装',ellipse(942,706,337,333)&(alt<3),14)
    g='绿化与场地'
    for name,zone in [('西北山林',box(360,110,967,492)),('东北林带',box(1110,80,1777,576)),('东侧绿地',box(1480,350,1800,1105)),('北侧绿地',box(80,90,1785,560)),('南侧绿地',y>914),('西侧绿地',x<657),('广场绿化',np.ones(len(x),bool))]:
        put(g,name,'植被',zone&(turf|(alt>2.8)),19 if name=='西北山林' else 18)
    for name,zone in [('北区场地',y<505),('南区场地',y>914),('西区场地',x<685),('东区场地',x>1135),('中央场地',box(685,505,1136,915))]:
        put(g,name,'铺装',zone&(alt<3.5),3)
    put('复核','边缘与未决点','未定',(ids==0)|(h<-3.6),90)
    return ids

for start in range(0,len(pos),500000):
    sl=slice(start,start+500000);labels[sl]=classify(sl)
assert labels.min()>0
order=labels.argsort(kind='stable');offset=0;table=[];counts=np.bincount(labels)
for item in items.values():
    k=item['id'];n=int(counts[k]) if k<len(counts) else 0
    if not n:continue
    points=pos[order[offset:offset+n]];offset+=n
    lo,hi=np.percentile(points,[.5,99.5],axis=0)
    table.append(dict(item,count=n,lo=lo.round(3).tolist(),hi=hi.round(3).tolist()))
    print(k,item['name'],n,(hi-lo).round(1))
assert offset==len(labels)
labels.tofile(dest/'labels.u16')
manifest=dict(source='体育馆.sog',sha256=meta['sha256'],count=len(labels),labelsSha256=hashlib.sha256(labels).hexdigest(),rotation=rot.tolist(),translation=[0,194,0],objects=table)
(dest/'objects.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2))
