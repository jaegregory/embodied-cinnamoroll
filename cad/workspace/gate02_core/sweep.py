"""Independent R1 horn IK and separating-axis scan. Units: mm, degrees."""
from math import sin,cos,sqrt,acos,asin,radians,degrees,atan2,hypot
from itertools import product
from pathlib import Path
import json
import sys
from make_parts import check, ROOT

def dot(a,b):
    return sum(x*y for x,y in zip(a,b))

def cross(a,b):
    x,y,z=a
    i,j,k=b
    return (y*k-z*j,z*i-x*k,x*j-y*i)

def rot(p,r):
    # Columns of Ry(-p)Rx(r)
    return [(cos(p),0,sin(p)),(-sin(p)*sin(r),cos(r),cos(p)*sin(r)),
            (-sin(p)*cos(r),-sin(r),cos(p)*cos(r))]

def apply(mat,v):
    return tuple(dot(row,v) for row in zip(*mat))

def gap(fixed,moving,B):
    # Max projected separating gap. Positive = conservative lower bound on distance.
    A=rot(0,0)
    c,h=fixed
    d,k=moving
    diff=[v-w for v,w in zip(apply(B,d),c)]
    result=-float("inf")
    for n in A+B+[cross(x,y) for x in A for y in B]:
        length=sqrt(dot(n,n))
        if length<1e-10: continue
        span=sum(abs(dot(n,m))*w for m,w in zip(A+B,h+k))
        result=max(result,(abs(dot(diff,n))-span)/length)
    return result

def run(folder):
    check(folder)
    p=json.loads((folder/'manifest.json').read_text(encoding="utf-8"))['parameters']
    a,b,radius,L=[p[key] for key in ('Neck_Attach_Fwd_a','Neck_Attach_Lat_b',
                                     'Neck_Horn_Radius_r','Neck_Pushrod_Length_L')]
    lower=[((0,s*8,-6.5),(4,2,11.5)) for s in [-1,1]]
    # Fork and plate rectangles before drilling. Excludes bosses, screw heads and harness.
    upper=[((s*8,0,3),(2,4,8)) for s in [-1,1]]
    upper.append((((a-6)/2,0,12.5),((a+16)/2,b+6,1.5)))
    upper.extend([((a,s*b+dy,3.5),(4,1,7.5)) for s,dy in product((-1,1),(-4,4))])
    stats=[]
    minimum=(float('inf'),)
    conflicts=[]
    for P,R in product(range(-15,31),range(-15,16)):
        B=rot(radians(P),radians(R))
        sep=min(gap(f,m,B) for f,m in product(lower,upper))
        minimum=min(minimum,(sep,P,R))
        if sep<=0: conflicts.append([P,R])
        for y in (-b,b):
            i,j,k=apply(B,[a,y,0])
            x=i-p["Neck_Servo_Shaft_X"]
            dy=j-y
            z=k+p["Neck_Servo_Depth_hs"]
            cosine=(x*x+dy*dy+z*z+radius*radius-L*L)/(2*radius*hypot(x,z))
            if abs(cosine)>1: raise ValueError(f"Unreachable {P},{R},{y}")
            q=atan2(z,x)-acos(cosine)
            v=((x-radius*cos(q))/L,dy/L,(z-radius*sin(q))/L)
            if abs(dot(v,v)-1)>1e-8: raise ArithmeticError("Rod length")
            stats.append([degrees(q),abs(dot(v,(-sin(q),0,cos(q)))),
                          degrees(asin(abs(v[1]))),degrees(asin(abs(dot(v,B[1])))),
                          p['Neck_Servo_Shaft_Z']+radius*sin(q)-3.5-p['Yaw_Turntable_Top_Z']])
    q,lever,lo,hi,deck=zip(*stats)
    report=dict(poses=len(stats)//2,horn_deg=[min(q),max(q)],min_lever=min(lever),
                low_deg=max(lo),high_deg=max(hi),horn_tip_deck_gap_mm=min(deck),
                fork_min_gap_mm_P_R=minimum,fork_envelope_overlap=conflicts)
    print(json.dumps(report,indent=2))
    if conflicts or min(deck)<=0: sys.exit(2)

if __name__=="__main__":
    run(Path(sys.argv[1]) if len(sys.argv)>1 else ROOT/'step')
