#!/usr/bin/env python3
"""Complex AC solution on 2*N*N metal nodes. Neumann ends. No resistor coarsening.
The rank-one correction at each vertical frequency includes a tap on each row.
The 16 drive leads share a resistive M4 bus. All quantities in SI unless marked.
"""
import argparse, json, os, re
from pathlib import Path
import numpy as np
from scipy.fft import idct
from scipy.sparse import diags, eye, kron, bmat, coo_matrix
from scipy.sparse.linalg import spsolve

NF=16

def feeds(q):
    # M1..M3 through 16 contact stacks, common horizontal stripe, 16 M4 stubs.
    common=q['rv']*2/q['pickups']+q['rs4']*q['bus_squares']
    lead=q['rv']+q['rs5']*q['stub_squares']
    seg=q['rs4']*q['seg_squares']
    bus=np.minimum.outer(np.arange(NF),np.arange(NF))*seg
    return bus+common+lead*np.eye(NF)
def model(n,q,f):
    s=2j*np.pi*f
    k=np.arange(n)
    d=2-2*np.cos(np.pi*k/n)
    # Rows are on M3, columns on M4. The via at every coordinate is explicit.
    basis=np.sqrt(2/n)*np.cos(np.pi/n*k[:,None]*(np.arange(NF)+.5))
    basis[0,:]=1/np.sqrt(n)
    b0=basis[:,0]
    ax=d[None,:]/q['rx']+s*q['c4']
    ay=d[:,None]/q['ry']+s*q['c5']
    v=1/q['rv']
    inv=1/(ax*ay+v*(ax+ay))
    f44=(ay+v)*inv
    f55=(ax+v)*inv
    f45=v*inv
    # Apply shunt loads on the M4 column x=0 using Sherman-Morrison, one per y mode.
    yc=s*q['ce']
    correction=1/(1+yc*(f55@np.square(b0)))
    cross=f55@(basis*b0[:,None])
    z=basis.T@(((np.square(b0)@f55)[:,None])*basis)
    z-=cross.T@((np.square(b0)*yc*correction)[:,None]*cross)
    i=np.linalg.solve(z+feeds(q),np.ones(NF))
    zin=1/i.sum()
    w=i*zin
    edge=idct(b0*correction*(cross@w),type=2,norm='ortho')
    return zin,edge,w

def direct(n,q,f):
    # Independent nodal solve of a small test system checks the modal algebra.
    D=diags([-np.ones(n-1),np.r_[1,2*np.ones(n-2),1],-np.ones(n-1)],[-1,0,1])
    I=eye(n*n);v=I/q['rv'];s=2j*np.pi*f
    h=kron(eye(n),D)/q['rx']+s*q['c4']*I+v
    a=kron(D,eye(n))/q['ry']+s*q['c5']*I+v
    a+=diags((np.arange(n*n)%n==0)*(s*q['ce']))
    B=coo_matrix((np.ones(NF),(n*n+np.arange(NF),np.arange(NF))),shape=(2*n*n,NF)).tocsr()
    F=np.linalg.inv(feeds(q))
    system=bmat([[h,-v],[-v,a]],format="csr")+B@coo_matrix(F)@B.T
    x=spsolve(system,B@(F@np.ones(NF)))
    ips=F@(1-B.T@x)
    return 1/ips.sum(),x[n*n::n]/ips.sum(),ips/ips.sum()

def params(m,field,corner,screen,characterization):
    p=field['itf'][corner]
    factor=p['er']/4.1
    f=next(s for s in field['solutions'] if s['screen']==screen and s['step_nm']==10)
    assert m['feed_Via3']==NF
    # Exact geometry constants drawn by frontend.py, all in nm.
    edge=720000
    x0,y0=m['first_center_nm']
    bus_width=2420
    bus=(x0-(edge+8680))/bus_width
    stub=(y0-(34020+1850))/290
    dx,dy=m['pitch_nm']
    width=m['metal_width_nm']
    rx=p['r3']*dx/width
    ry=p['r4']*dy/width
    # Physical 5L receiver M4 leads and M3/M2/M1 landings. LEF
    # area/fringe terms in fF/um. This is a modeled extension, not extracted PEX.
    length=np.mean((x0-(edge+6720*(np.arange(1000)%6)+5780))/1000)
    clead=(length*(.26*.00894+2*.045)+.74*(.2*.012+2*.0448)+
           1.35*(.22*.0181+2*.0447)+1.1*(.2*.0349+2*.0316))*factor
    # Actual CMOS5L extracted transistor small-signal capacitance, from
    # independent PSP PVT. Junction estimate uses the shared IHP diode model.
    gate=characterization['linearization'][corner]['gate_fF']
    mid={'min':.66,'typ':.60,'max':.54}[corner]
    diode=sum(a*c/(1+mid/u)**g for a,c,u,g in [(0.6084,.9371,.696,.3036),(3.12,.01821,.598,.01923),
        (4,.005,.7,.5),(1.407,.8252,.6628,.3171),(4.78,.03657,.5241,.1512),(4,.003,.7,.5)])
    return dict(pickups=16,bus_squares=bus,stub_squares=stub,
                seg_squares=dx/bus_width,rs4=p['r3'],rs5=p['r4'],rx=rx,ry=ry,rv=p['via'],
                c4=f['M3_pF']*1e-18*factor,c5=f['M4_pF']*1e-18*factor,ce=(gate+diode+clead)*1e-15,
                lead_fF=float(clead),liberty_fF=gate,diode_fF=diode)

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('geometry',type=Path)
    ap.add_argument('field',type=Path)
    ap.add_argument('dest',type=Path)
    ap.add_argument('--characterization',type=Path,required=True)
    args=ap.parse_args()
    m=json.loads(args.geometry.read_text())['streams'][0]
    field=json.loads(args.field.read_text())
    assert field['grid_hash']==m['grid_sha256']
    n=m['columns_M4']; assert n==m['rows_M3']==1000
    data={'grid_hash':field['grid_hash'],'layout_sha256':m['sha256'],'injections':NF,'nodes':2*n*n,'line_segments':2*n*(n-1),'via_branches':n*n}
    characterization=json.loads(args.characterization.read_text())
    q=params(m,field,'typ','open',characterization)
    a=model(23,q,1e10);b=direct(23,q,1e10)
    data['max_relative_error_n23']=float(max(np.max(np.abs(x/y-1)) for x,y in zip(a,b)))
    assert data['max_relative_error_n23']<1e-7
    data['cases']=[]
    args.dest.mkdir(exist_ok=True)
    for corner,screen in [('min','open'),('typ','open'),('typ','lower'),('typ','both'),('max','both')]:
        q=params(m,field,corner,screen,characterization)
        cmetal=(q['c4']+q['c5'])*n*n
        ct=cmetal+n*q['ce']
        case=dict(corner=corner,screen=screen,parameters=q,grid_pF=cmetal*1e12,total_ac_pF=ct*1e12,ac=[])
        for f in (1e6,10e6,100e6,1.e9):
            z,taps,w=model(n,q,f)
            if f==1.e6:
                r=float(z.real)
                assert abs(z.imag*2*np.pi*f*ct+1)<1e-4
                case['r_equiv_ohm']=r
                case['current_split']=list(w.real)
                assert all(w.real>0)
                out=np.c_[np.arange(n),taps.real,taps.imag]
                np.savetxt(args.dest/f'edge_{corner}_{screen}.csv',out,delimiter=',',fmt=['%d','%.9g','%.9g'],
                           header='row,real_Z_ohm,imag_Z_ohm',comments='')
            zeq=r+1/(2j*np.pi*f*ct)
            case['ac'].append(dict(f_Hz=f,real_Z_ohm=float(z.real),imag_Z_ohm=float(z.imag),
                input_model_error=float(abs((zeq-z)/z)),tap_spread_ohm=float(np.max(abs(taps-taps[0]))),
                tap0_real_ohm=float(taps[0].real),tap999_real_ohm=float(taps[-1].real)))
        data['cases'].append(case)
        print(corner,screen,round(ct*1e12,4),'pF',round(r,6),'ohm',case['ac'][-1],flush=True)
    (args.dest/'modal.json').write_text(json.dumps(data,indent=2)+'\n')
if __name__=='__main__':main()
