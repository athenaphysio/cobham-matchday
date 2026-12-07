"""Hard edge clean for cut-out headshots: trims wispy hair and any white halo."""
import sys, numpy as np
from PIL import Image
from scipy import ndimage as nd

def disk(r):
    y,x=np.ogrid[-r:r+1,-r:r+1]; return x*x+y*y<=r*r

def clean(im, open_r=4, shave=4, band=14, feather=1.0, cut_white=True):
    a=np.array(im.convert('RGBA')).astype(np.float32)
    H,W=a.shape[:2]; pad=40
    m=a[...,3]>200
    # cut away whitish, colourless pixels near the outline in the head area (leftover background)
    d0=nd.distance_transform_edt(m)
    rgb=a[...,:3]; mn=rgb.min(-1); sat=rgb.max(-1)-mn
    whiteish=(mn>140)&(sat<40)
    head=np.zeros_like(m); head[:int(H*0.6),:]=True
    for _ in range(3 if cut_white else 0):
        cut=whiteish&(d0<30)&head&m
        m=m&~cut
        d0=nd.distance_transform_edt(m)
    # pad: treat the bottom (shirt cut off by the frame) as solid so it is not eaten
    mp=np.zeros((H+2*pad,W+2*pad),bool); mp[pad:pad+H,pad:pad+W]=m
    mp[pad+H:, :]=np.repeat(mp[pad+H-1:pad+H,:],pad,0)
    # remove wisps thinner than about 2*open_r px
    mp=nd.binary_opening(mp,structure=disk(open_r))
    lab,n=nd.label(mp)
    if n>1:
        sizes=nd.sum(mp,lab,range(1,n+1)); mp=lab==(np.argmax(sizes)+1)
    mp=nd.binary_fill_holes(mp)
    mp=nd.binary_erosion(mp,structure=disk(shave))
    m2=mp[pad:pad+H,pad:pad+W]
    # recolour the outer band from colour found deeper inside, where the edge is lighter
    dist=nd.distance_transform_edt(m2)
    deep=dist>=band
    if deep.any():
        _,(iy,ix)=nd.distance_transform_edt(~deep,return_indices=True)
        inner=nd.uniform_filter(a[...,:3],size=(7,7,1))[iy,ix]
        lum=lambda c:c@np.array([.3,.59,.11],np.float32)
        lighter=lum(a[...,:3])>lum(inner)+6
        w=np.clip((band-dist)/band,0,1)**0.7
        w=np.where(lighter,w,w*0.35)[...,None]
        a[...,:3]=a[...,:3]*(1-w)+inner*w
    alpha=nd.gaussian_filter(m2.astype(np.float32)*255,feather)
    alpha=np.minimum(alpha,np.where(m2,255,alpha))
    alpha[H-3:,:]=np.maximum(alpha[H-3:,:],a[H-3:,:,3]*m2[H-3:,:])
    a[...,3]=alpha
    return Image.fromarray(a.clip(0,255).astype(np.uint8),'RGBA')

if __name__=='__main__':
    # grey or white hair, or a white headguard: do not cut whitish pixels, trim harder instead
    KEEP_WHITE={'photo-22.png','photo-23.png','photo-25.png'}
    for src in sys.argv[2:]:
        k=src.split('/')[-1] in KEEP_WHITE
        clean(Image.open(src),cut_white=not k,shave=6 if k else 4,open_r=5 if k else 4).save(sys.argv[1]+'/'+src.split('/')[-1])
