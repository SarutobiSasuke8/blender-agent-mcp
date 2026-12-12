"""Compare a mesh against ground-aligned orthographic front and right PNGs."""
import bpy
import numpy as np


def reference(path):
    img = bpy.data.images.load(str(path), check_existing=False)
    # Read display values directly for palette sampling and display luma.
    img.colorspace_settings.name = 'Non-Color'
    w, h = img.size
    pixels = np.empty(h*w*4, dtype='f')
    img.pixels.foreach_get(pixels)
    rgba = pixels.reshape(h,w,4)
    if np.min(rgba[:,:,3]) < .2:
        mask = rgba[:,:,3] > .5
    else:
        mask = np.max(abs(rgba[:,:,:3]-rgba[0,0,:3]),axis=2) > .035
    ys, xs = np.where(mask)
    if len(xs)<100 or len(xs)>.95*w*h:
        raise ValueError('need isolated reference on transparent or plain background')
    crop = mask[ys.min():ys.max()+1,xs.min():xs.max()+1]
    if min(crop.shape)<12:
        raise ValueError('reference too thin')
    if not .16 <= crop.shape[0]/crop.shape[1] <= 7:
        raise ValueError('reference proportions outside supported range')
    srgb = np.clip(rgba[:,:,:3][mask],0,1)
    # Count 4-bit colour cells to avoid choosing a single highlight or shadow.
    bins = np.clip((srgb*15).round().astype(int),0,15) @ np.array([256,16,1])
    swatches = []
    for key in np.argsort(-np.bincount(bins,minlength=4096))[:48]:
        sample = srgb[bins==key]
        if len(sample)==0:
            break
        c = sample.mean(0)
        if max(c)<.13 or min(c)>.95 or any(np.linalg.norm(c-a)<.22 for a in swatches):
            continue
        swatches.append(c)
        if len(swatches)==5:
            break
    # Prefer the most frequent colourful cell over near-neutral outlines.
    swatches.sort(key=lambda c: max(c)-min(c) < .18)
    palette = ['#'+''.join('%02X'%int(round(255*float(ch))) for ch in c) for c in swatches]
    bpy.data.images.remove(img)
    return crop,palette,float((srgb @ np.array([.2126,.7152,.0722])).mean())


def projection(vertices, triangles, axis, n=224):
    # Rasterise the actual mesh once per view. A global Y/Z scale is then
    # equivalent to resampling the projected mask in the corresponding axes.
    p = vertices[:,[axis,2]].copy()
    p -= p.min(0)
    width, height = p.max(0)
    p *= (n-1) / np.array([width,height])
    projected = np.zeros((n-1,n-1),bool)
    for a,b,c in p[triangles]:
        ab,ac = b-a,c-a
        det = ab[0]*ac[1]-ac[0]*ab[1]
        if abs(det)<1e-8:
            continue
        x0,y0 = np.floor(np.minimum(np.minimum(a,b),c)).astype(int)
        x1,y1 = np.minimum(n-1,np.ceil(np.maximum(np.maximum(a,b),c))).astype(int)
        yy,xx = np.mgrid[y0:y1,x0:x1]
        dx,dy = xx+.5-a[0],yy+.5-a[1]
        u,v = (dx*ac[1]-dy*ac[0])/det,(dy*ab[0]-dx*ab[1])/det
        projected[y0:y1,x0:x1] |= (u>=0)&(v>=0)&(u+v<=1)
    return projected,float(height/width)


def coverage(mask, aspect, n=192):
    # Fit the longer dimension, centre in X and anchor to the ground.
    w, h = round(n/max(1.,aspect)), round(n*min(1.,aspect))
    field = np.zeros((n,n),bool)
    left = (n-w)//2
    ys = ((np.arange(h)+.5)*mask.shape[0]/h).astype(int)
    xs = ((np.arange(w)+.5)*mask.shape[1]/w).astype(int)
    field[:h,left:left+w] = mask[ys[:,None],xs]
    return field


def measure(mask, aspect, reference_mask):
    target_aspect = reference_mask.shape[0]/reference_mask.shape[1]
    expected = coverage(reference_mask,target_aspect)
    def score(factor):
        candidate = coverage(mask,aspect*factor)
        return round(float(np.sum(expected&candidate)/np.sum(expected|candidate)),5)
    return score, target_aspect/aspect


def fit(objects, front, side, rounds):
    coords, faces = [], []
    for part in objects:
        start = len(coords)
        coords.extend((part.matrix_world @ v.co)[:] for v in part.data.vertices)
        faces.extend([start+i for i in t.vertices] for t in part.data.loop_triangles)
    vertices, triangles = np.array(coords), np.array(faces)
    front_score, h_goal = measure(*projection(vertices,triangles,0),front)
    if side is not None:
        side_score, ratio = measure(*projection(vertices,triangles,1),side)
    trials = []
    def test(height, depth):
        h, d = (round(float(np.clip(f,.72,1.36)),5) for f in (height,depth))
        if any((h,d)==(t['height_multiplier'],t['depth_multiplier']) for t in trials):
            return
        f = front_score(h)
        row = dict(height_multiplier=h,depth_multiplier=d,silhouette_iou=f)
        if side is not None:
            row['side_iou'] = side_score(h/d)
        row['mean_iou'] = round((f+row.get('side_iou',f))*.5,6)
        trials.append(row)

    test(1,1)
    def best():
        # Keep the original as an option and never trade away either view.
        eligible = (t for t in trials if t['silhouette_iou']>=trials[0]['silhouette_iou']
                    and t.get('side_iou',0)>=trials[0].get('side_iou',0))
        return max(eligible,key=lambda t:t['mean_iou'])

    if rounds:
        for h in (h_goal,1+.6*(h_goal-1),1.):
            h = np.clip(h,.72,1.36)
            test(h,1.)
            if side is not None:
                test(h,h/ratio)
                test(h,h)
    if rounds==2:
        pivot = best()
        for dh in (0,-.045,.045,-.02,.02):
            h = pivot['height_multiplier']+dh
            if side is None:
                test(h,1.)
            else:
                for delta in (0,-.04,.04):
                    test(h,pivot['depth_multiplier']+delta)
                test(h,h/ratio)
    choice = best()
    result = dict(reference_aspect=round(front.shape[0]/front.shape[1],5), candidates=trials,
                  chosen_height_multiplier=choice['height_multiplier'],
                  chosen_depth_multiplier=choice['depth_multiplier'],
                  best_iou=choice['silhouette_iou'],mean_iou=choice['mean_iou'])
    if side is not None:
        result.update(best_side_iou=choice['side_iou'],side_aspect=round(side.shape[0]/side.shape[1],5))
    return result
