import json,struct,sys,io
from PIL import Image
src,dst,maxsize=sys.argv[1],sys.argv[2],int(sys.argv[3]) if len(sys.argv)>3 else 1024
with open(src,'rb') as f:
    magic,ver,length=struct.unpack('<III',f.read(12))
    clen,ctype=struct.unpack('<II',f.read(8)); js=json.loads(f.read(clen))
    blen,btype=struct.unpack('<II',f.read(8)); bin_off=f.tell()
    # web copy: strip morph targets (5161 keys = bulk), keep skeleton/meshes
    morph_acc=set()
    for mesh in js.get('meshes',[]):
        mesh.pop('weights',None)
        for prim in mesh.get('primitives',[]):
            for tgt in prim.pop('targets',[]) or []:
                morph_acc.update(tgt.values())
    for node in js.get('nodes',[]): node.pop('weights',None)
    print('morph accessors stripped',len(morph_acc))
    # strip wardrobe alternates from web copy (default look only)
    alt_meshes=set()
    for node in js.get('nodes',[]):
        ex=node.get('extras',{}) or {}
        w=ex.get('xxxsl_wardrobe',{}) if isinstance(ex,dict) else {}
        vis=(node.get('extensions',{}) or {}).get('KHR_node_visibility',{}).get('visible',True)
        if (isinstance(w,dict) and w.get('default_on') is False) or vis is False:
            if 'mesh' in node: alt_meshes.add(node['mesh']); del node['mesh']
    print('alternate meshes stripped',len(alt_meshes))
    views=js.get('bufferViews',[]); images=js.get('images',[])
    print('images',len(images),'views',len(views))
    new_data={}  # view index -> bytes
    for i,img in enumerate(images):
        vi=img.get('bufferView')
        if vi is None: continue
        v=views[vi]; f.seek(bin_off+v.get('byteOffset',0)); data=f.read(v['byteLength'])
        try:
            im=Image.open(io.BytesIO(data)); im.load()
        except Exception as e:
            print(i,'skip',e); continue
        if max(im.size)>maxsize:
            im.thumbnail((maxsize,maxsize),Image.LANCZOS)
        out=io.BytesIO()
        if im.mode in ('RGBA','LA','P'):
            im=im.convert('RGBA'); im.save(out,'WEBP',quality=82,method=4); mime='image/webp'
        else:
            im=im.convert('RGB'); im.save(out,'WEBP',quality=85,method=4); mime='image/webp'
        b=out.getvalue()
        if len(b)<len(data):
            new_data[vi]=b; img['mimeType']=mime
        if i%50==0: print(i,im.size,len(data),'->',len(b))
    # rebuild binary: copy views in order, patch offsets; keep other data via views only? Buffers may have gaps; rebuild from views sorted, update offsets, keep alignment 4
    # Read all view bytes (streaming per view)
    offsets={}
    with open(dst+'.bin','wb') as out:
        for mi in alt_meshes:
            for prim in js['meshes'][mi].get('primitives',[]):
                morph_acc.add(prim.get('indices')); morph_acc.update(prim.get('attributes',{}).values())
        morph_acc.discard(None)
        used=set()
        for ai,acc in enumerate(js.get('accessors',[])):
            if ai not in morph_acc and 'bufferView' in acc: used.add(acc['bufferView'])
        kept_mats=set()
        for node in js.get('nodes',[]):
            if 'mesh' in node:
                for prim in js['meshes'][node['mesh']].get('primitives',[]):
                    if 'material' in prim: kept_mats.add(prim['material'])
        kept_tex=set()
        def walk(o):
            if isinstance(o,dict):
                if 'index' in o and 'texCoord' in o: kept_tex.add(o['index'])
                for v in o.values(): walk(v)
            elif isinstance(o,list):
                for v in o: walk(v)
        for mi in kept_mats: walk(js.get('materials',[])[mi])
        kept_img=set()
        for ti in kept_tex:
            tex=js.get('textures',[])[ti]
            if 'source' in tex: kept_img.add(tex['source'])
        print('kept mats',len(kept_mats),'tex',len(kept_tex),'img',len(kept_img))
        for ii,img in enumerate(images):
            if ii in kept_img and 'bufferView' in img: used.add(img['bufferView'])
        print('views used',len(used),'of',len(views))
        for vi,v in enumerate(views):
            if vi not in used:
                v['byteOffset']=0; v['byteLength']=0; continue
            if vi in new_data: data=new_data[vi]
            else:
                f.seek(bin_off+v.get('byteOffset',0)); data=f.read(v['byteLength'])
            pad=(4-out.tell()%4)%4; out.write(b'\0'*pad)
            offsets[vi]=out.tell(); out.write(data); v['byteOffset']=offsets[vi]; v['byteLength']=len(data)
        total=out.tell()
    js['buffers'][0]['byteLength']=total
    # extensions: webp
    ext=js.setdefault('extensionsUsed',[])
    if 'EXT_texture_webp' not in ext: ext.append('EXT_texture_webp')
    for tex in js.get('textures',[]):
        src_i=tex.get('source')
        if src_i is not None and images[src_i].get('mimeType')=='image/webp':
            tex.setdefault('extensions',{})['EXT_texture_webp']={'source':src_i}
    jb=json.dumps(js,separators=(',',':')).encode(); jb+=b' '*((4-len(jb)%4)%4)
    with open(dst,'wb') as out, open(dst+'.bin','rb') as bf:
        out.write(struct.pack('<III',0x46546C67,2,12+8+len(jb)+8+total))
        out.write(struct.pack('<II',len(jb),0x4E4F534A)); out.write(jb)
        out.write(struct.pack('<II',total,0x004E4942))
        while True:
            chunk=bf.read(8<<20)
            if not chunk: break
            out.write(chunk)
print('done')
