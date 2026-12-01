"""Pack a Meshy character GLB: base colour 1024, normal 512, metal/rough 256 (JPEG),
keep only the listed animations and drop their now-unused data.
Usage: python3 pack_char.py src.glb dst.glb Anim1,Anim2,...
"""
import json, struct, sys, io
from PIL import Image

src, dst = sys.argv[1], sys.argv[2]
keep = set(sys.argv[3].split(',')) if len(sys.argv) > 3 else None
b = open(src, 'rb').read()
jl = struct.unpack('<I', b[12:16])[0]; j = json.loads(b[20:20 + jl])
bo = 20 + jl; bl = struct.unpack('<I', b[bo:bo + 4])[0]; binc = b[bo + 8: bo + 8 + bl]

if keep is not None:
    j['animations'] = [a for a in j.get('animations', []) if a.get('name') in keep]

# texture role -> size
role = {}
for m in j.get('materials', []):
    pbr = m.get('pbrMetallicRoughness', {})
    if 'baseColorTexture' in pbr: role[j['textures'][pbr['baseColorTexture']['index']]['source']] = 1024
    if 'normalTexture' in m: role[j['textures'][m['normalTexture']['index']]['source']] = 512
    if 'metallicRoughnessTexture' in pbr: role[j['textures'][pbr['metallicRoughnessTexture']['index']]['source']] = 256

# used accessors
used = set()
for me in j['meshes']:
    for p in me['primitives']:
        used.update(p['attributes'].values())
        if 'indices' in p: used.add(p['indices'])
        for t in p.get('targets', []): used.update(t.values())
for s in j.get('skins', []):
    if 'inverseBindMatrices' in s: used.add(s['inverseBindMatrices'])
for a in j.get('animations', []):
    for sm in a['samplers']: used.update((sm['input'], sm['output']))
amap = {}; accs = []
for i, a in enumerate(j['accessors']):
    if i in used: amap[i] = len(accs); accs.append(a)
for me in j['meshes']:
    for p in me['primitives']:
        p['attributes'] = {k: amap[v] for k, v in p['attributes'].items()}
        if 'indices' in p: p['indices'] = amap[p['indices']]
        if 'targets' in p: p['targets'] = [{k: amap[v] for k, v in t.items()} for t in p['targets']]
for s in j.get('skins', []):
    if 'inverseBindMatrices' in s: s['inverseBindMatrices'] = amap[s['inverseBindMatrices']]
for a in j.get('animations', []):
    for sm in a['samplers']: sm['input'] = amap[sm['input']]; sm['output'] = amap[sm['output']]
j['accessors'] = accs

views = j['bufferViews']; newdata = {}
for k, im in enumerate(j.get('images', [])):
    v = views[im['bufferView']]; raw = binc[v.get('byteOffset', 0): v.get('byteOffset', 0) + v['byteLength']]
    I = Image.open(io.BytesIO(raw)).convert('RGB'); s = role.get(k, 512)
    if max(I.size) > s: I = I.resize((s, s), Image.LANCZOS)
    o = io.BytesIO(); I.save(o, 'JPEG', quality=85, optimize=True); newdata[im['bufferView']] = o.getvalue(); im['mimeType'] = 'image/jpeg'
uv = {a['bufferView'] for a in accs if 'bufferView' in a} | {im['bufferView'] for im in j.get('images', [])}
vmap = {}; nv = []; out = bytearray()
for i, v in enumerate(views):
    if i not in uv: continue
    data = newdata.get(i) or binc[v.get('byteOffset', 0): v.get('byteOffset', 0) + v['byteLength']]
    while len(out) % 4: out.append(0)
    v = dict(v); v['byteOffset'] = len(out); v['byteLength'] = len(data); out += data
    vmap[i] = len(nv); nv.append(v)
while len(out) % 4: out.append(0)
for a in accs:
    if 'bufferView' in a: a['bufferView'] = vmap[a['bufferView']]
for im in j.get('images', []): im['bufferView'] = vmap[im['bufferView']]
j['bufferViews'] = nv; j['buffers'] = [{'byteLength': len(out)}]
js = json.dumps(j, separators=(',', ':')).encode()
while len(js) % 4: js += b' '
glb = struct.pack('<III', 0x46546C67, 2, 12 + 8 + len(js) + 8 + len(out)) + struct.pack('<II', len(js), 0x4E4F534A) + js + struct.pack('<II', len(out), 0x004E4942) + bytes(out)
open(dst, 'wb').write(glb)
print(dst, round(len(glb) / 1e6, 2), 'MB', [a['name'] for a in j.get('animations', [])])
