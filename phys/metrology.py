#!/usr/bin/env python3
"""Independent GDS/OAS geometry reader for the SG13CMOS5L grid.
The measurements use actual recursive polygons, not GDS names or the generator.
"""
import argparse,hashlib,json
from pathlib import Path
import gdstk
import numpy as np

N,DX,DY=1000,520,630
FIRST,Y=762000,41895
WIDTH,HEIGHT=1289280,710640
EXPECTED={(30,0),(49,0),(50,0)}
FORBIDDEN={66,67,125,126,133,134}

def need(value,msg):
    if not value: raise ValueError(msg)

def rectangles(top,layer,predicate):
    result=[]
    for p in top.get_polygons(layer=layer,datatype=0):
        (x,y),(xx,yy)=p.bounding_box()
        box=np.rint(np.array([x,y,xx,yy])*1000).astype(np.int64)
        if not predicate(box):continue
        need(np.allclose(box,np.array([x,y,xx,yy])*1000,atol=1e-5,rtol=0),"off-grid read")
        need(np.all(box%5==0) and abs(p.area()*1e6-(box[2]-box[0])*(box[3]-box[1]))<.1,"nonrectangular/off-grid mesh")
        result.append(box)
    return np.array(result,dtype=np.int64)

def inspect(path,standalone):
    reader={".gds":gdstk.read_gds,".oas":gdstk.read_oas}[path.suffix]
    lib=reader(str(path))
    need(abs(lib.unit-1e-6)<1e-15 and abs(lib.precision-1e-9)<1e-17,"database units")
    roots=lib.top_level();need(len(roots)==1,"one root");top=roots[0]
    layers=lib.layers_and_datatypes()|lib.layers_and_texttypes()
    # TopMetal1 nofill is permitted by Tiny Tapeout but no top drawing or pins.
    need(not any(l in FORBIDDEN and not (l==126 and d==23) for l,d in layers),"illegal upper metal in 5L")
    bounds=np.rint(np.array(top.bounding_box())*1000).astype(int).tolist()
    if not standalone:need(bounds==[[0,0],[WIDTH,HEIGHT]],"macro outline")
    x1=FIRST-145; x2=FIRST+DX*(N-1)+145
    y1=Y-145;y2=Y+DY*(N-1)+145
    rows=rectangles(top,30,lambda b: b[0]==x1 and b[2]==x2 and b[1]>=y1)
    cols=rectangles(top,50,lambda b: b[0]>=x1 and b[1]==y1 and b[3]==y2)
    # The exact Via3 crosspoints exclude the separate driver feed cuts below row 0.
    cuts=rectangles(top,49,lambda b: b[0]>=FIRST-95 and b[1]>=Y-95)
    feeds=rectangles(top,49,lambda b: b[0]>=FIRST-95 and b[1]<Y-95 and b[1]>30000)
    need(len(rows)==len(cols)==N and len(cuts)==N*N and len(feeds)==16,"row/column/via cardinality")
    rows=rows[rows[:,1].argsort()];cols=cols[cols[:,0].argsort()]
    need(np.all(rows[:,3]-rows[:,1]==290) and np.all(cols[:,2]-cols[:,0]==290),"width")
    xs=(cols[:,0]+cols[:,2])//2;ys=(rows[:,1]+rows[:,3])//2
    need(np.array_equal(xs,FIRST+DX*np.arange(N)) and np.array_equal(ys,Y+DY*np.arange(N)),"center/pitch")
    need(np.all(cuts[:,2:]-cuts[:,:2]==190),"cut dimensions")
    need(np.all((cuts[:,0]+95-FIRST)%DX==0) and np.all((cuts[:,1]+95-Y)%DY==0),"cut positions")
    xi=(cuts[:,0]+95-FIRST)//DX;yi=(cuts[:,1]+95-Y)//DY
    need(np.all((0<=xi)&(xi<N)&(0<=yi)&(yi<N)),"cut range")
    count=np.bincount(yi*N+xi,minlength=N*N);need(len(count)==N*N and np.all(count==1),"missing or duplicate pair")
    need(np.array_equal(np.sort(feeds[:,0])+95,xs[:16]),"feed coordinates")
    digest=hashlib.sha256()
    for arr in (rows,cols,cuts[(yi*N+xi).argsort()]):digest.update(arr.astype("<i4").tobytes())
    return dict(path=str(path),sha256=hashlib.sha256(path.read_bytes()).hexdigest(),root=top.name,standalone=standalone,bbox_nm=bounds,cell_count=len(lib.cells),pdk="ihp-sg13cmos5l",rows_M3=N,columns_M4=N,unique_Via3_intersections=N*N,feed_Via3=len(feeds),first_center_nm=[FIRST,Y],last_center_nm=[int(xs[-1]),int(ys[-1])],pitch_nm=[DX,DY],metal_width_nm=290,cut_width_nm=190,missing=0,duplicates=0,grid_sha256=digest.hexdigest())

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("paths",nargs="+",type=Path);p.add_argument("--standalone",action="store_true");p.add_argument("--output",type=Path,required=True);a=p.parse_args()
    streams=[inspect(p,a.standalone) for p in a.paths]
    need(len({s["grid_sha256"] for s in streams})==1,"grid changed across streams")
    result=dict(reader=gdstk.__version__,streams=streams);a.output.parent.mkdir(exist_ok=True,parents=True)
    a.output.write_text(json.dumps(result,indent=2)+"\n");print(json.dumps(result,indent=2))
