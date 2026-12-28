#!/usr/bin/env python3
"""Electrostatic common-mode capacitance of one periodic SG13CMOS5L unit cell.

Finite volumes on a tensor mesh, symmetry at half pitch. Conductors are
equipotential. No inter-wire C is counted twice as a cap to substrate.
"""
import argparse,json,math,os,re
from pathlib import Path
import numpy as np
import scipy.sparse as sp
import pyamg

def tech(corner='typ'):
    t=(Path(os.environ['PDK_ELECTRICAL'])/'libs.tech/parasitics/itf'/f'sg13cmos5l_{corner}.itf').read_text()
    def val(name,key):
        return float(re.search(r'(?m)^\w+\s+'+name+r'\s+\{[^}]*\b'+key+r'=([0-9.]+)',t)[1])
    # The injection bus also has Via1, Via2, Via3 stacks.
    assert all(val('Via'+str(i),'RPV')==val('Via3','RPV') for i in (1,2))
    return dict(er=val('ox4','ER'),r3=val('Metal3','RPSQ'),r4=val('Metal4','RPSQ'),
                via=val('Via3','RPV'),m3_um=val('Metal3','THICKNESS'),m4_um=val('Metal4','THICKNESS'))

def axes(bounds,h,coarse=False):
    parts=[]
    for a,b in zip(bounds[:-1],bounds[1:]):
        step=h
        if coarse and b<=2490:step=max(h,120)
        if coarse and a>=4550:step=max(h,40)
        parts.append(np.linspace(a,b,max(1,math.ceil((b-a)/step))+1)[:-1])
    return np.r_[np.concatenate(parts),bounds[-1]]*1.e-9

def values(s):
    h=np.diff(s)
    # Integrated edge conductance in the gradient direction, dual cell
    # widths in the transverse directions (half volume at symmetry planes).
    g=1/h
    return sp.diags([-g,np.r_[g,0]+np.r_[0,g],-g],[-1,0,1],format='csr'),sp.diags((np.r_[h,0]+np.r_[0,h])*.5,format='csr')

def estimate(m,screen,h):
    p=tech()
    # Heights follow the IHP KLayout d25 stack (nm above substrate).
    assert p['m3_um']==p['m4_um']==.49 and screen in ('open','lower','both')
    x=axes([0,m['cut_width_nm']/2,m['metal_width_nm']/2,m['pitch_nm'][0]/2],h)
    y=axes([0,m['cut_width_nm']/2,m['metal_width_nm']/2,m['pitch_nm'][1]/2],h)
    z=axes(([0,2490] if screen=='open' else [2490])+[3030,3520,4060,4550,5400],h,True)
    X,Y,Z=np.meshgrid(x*1e9,y*1e9,z*1e9,indexing='ij')
    h4=(Y<=m['metal_width_nm']/2+.01)&(Z>3029.99)&(Z<3520.01)
    v5=(X<=m['metal_width_nm']/2+.01)&(Z>4059.99)&(Z<4550.01)
    cut=(np.maximum(X,Y)<=m['cut_width_nm']/2+.01)&(Z>3519.99)&(Z<4060.01)
    copper=h4|v5|cut
    ground=Z<z[0]*1e9+.01
    if screen=='both': ground|=Z>5399.99
    unknown=~(copper|ground).ravel()
    kx,wx=values(x);ky,wy=values(y);kz,wz=values(z)
    kron=lambda a,b,c:sp.kron(sp.kron(a,b,format='csr'),c,format='csr')
    lap=(kron(kx,wy,wz)+kron(wx,ky,wz)+kron(wx,wy,kz))*1e9
    solution=copper.ravel().astype(float)
    a=lap[unknown,:][:,unknown]
    b=-(lap@solution)[unknown]
    solver=pyamg.ruge_stuben_solver(a)
    residual=[]
    solution[unknown]=solver.solve(b,tol=2e-12,maxiter=200,accel="cg",residuals=residual)
    err=float(np.linalg.norm(a@solution[unknown]-b)/np.linalg.norm(b))
    # Nodes on the perimeter of the via are split at the middle of the via height.
    q=(lap@solution).reshape(copper.shape)*4*8.8541878128e-12*p['er']*1e-9
    scale=m['unique_Via3_intersections']*1.e12
    c4=float(q[copper&(Z<=3790.01)].sum()*scale)
    c5=float(q[copper&(Z>3790.01)].sum()*scale)
    imbalance=float(abs(q[ground].sum()*scale+c4+c5)/(c4+c5))
    assert err<1e-9 and imbalance<1e-7 and min(c4,c5)>0
    return dict(screen=screen,step_nm=h,shape=list(X.shape),free_nodes=int(unknown.sum()),
        M3_pF=c4,M4_pF=c5,common_pF=c4+c5,charge_error=imbalance,relative_residual=err)

if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('geometry',type=Path)
    ap.add_argument('--output',type=Path,default=Path('reports/field.json'))
    args=ap.parse_args()
    m=json.loads(args.geometry.read_text())['streams'][0]
    records=[]
    for mode in ('open','lower','both'):
        for h in [40,20,10]:
            d=estimate(m,mode,h)
            print(d,flush=True);records.append(d)
    args.output.write_text(json.dumps(dict(grid_hash=m['grid_sha256'],itf={c:tech(c) for c in ('min','typ','max')},solutions=records),indent=2)+'\n')
