"""Vertex-clustering decimation for single-mesh Meshy GLBs (no external libs).
Clusters by (position cell, UV cell) so UV seams stay intact.
Keeps only the base-colour texture (JPEG, resized). Usage:
  python3 decimate_glb.py src.glb dst.glb target_tris tex_size
"""
import json, struct, sys, io
import numpy as np
from PIL import Image

CT = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
NC = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4}


def load(src):
    b = open(src, 'rb').read()
    jl = struct.unpack('<I', b[12:16])[0]; j = json.loads(b[20:20 + jl])
    bo = 20 + jl; bl = struct.unpack('<I', b[bo:bo + 4])[0]; binc = b[bo + 8: bo + 8 + bl]
    def acc(i):
        a = j['accessors'][i]; v = j['bufferViews'][a['bufferView']]
        off = v.get('byteOffset', 0) + a.get('byteOffset', 0); n = NC[a['type']]; dt = CT[a['componentType']]
        stride = v.get('byteStride')
        if stride and stride != n * np.dtype(dt).itemsize:
            raw = np.frombuffer(binc, np.uint8, a['count'] * stride, off).reshape(a['count'], stride)
            return raw[:, :n * np.dtype(dt).itemsize].copy().view(dt).reshape(a['count'], n)
        return np.frombuffer(binc, dt, a['count'] * n, off).reshape(a['count'], n).copy()
    p = j['meshes'][0]['primitives'][0]
    P = acc(p['attributes']['POSITION']).astype(np.float64)
    UV = acc(p['attributes']['TEXCOORD_0']).astype(np.float64)
    F = acc(p['indices']).reshape(-1, 3).astype(np.int64) if 'indices' in p else np.arange(len(P)).reshape(-1, 3)
    mat = j['materials'][p.get('material', 0)]
    ti = mat['pbrMetallicRoughness']['baseColorTexture']['index']
    im = j['images'][j['textures'][ti]['source']]; v = j['bufferViews'][im['bufferView']]
    tex = Image.open(io.BytesIO(binc[v.get('byteOffset', 0): v.get('byteOffset', 0) + v['byteLength']])).convert('RGB')
    return P, UV, F, tex


def cluster(P, UV, F, cells, uvq):
    lo = P.min(0); ext = (P.max(0) - lo).max(); cs = ext / cells
    q = np.floor((P - lo) / cs).astype(np.int64)
    key = (q[:, 0] * 8192 + q[:, 1]) * 8192 + q[:, 2]
    uk, inv = np.unique(key, return_inverse=True)
    n = len(uk); cnt = np.bincount(inv, minlength=n).astype(np.float64)
    NP = np.stack([np.bincount(inv, P[:, k], n) for k in range(3)], 1) / cnt[:, None]
    NF = inv[F]
    ok = (NF[:, 0] != NF[:, 1]) & (NF[:, 1] != NF[:, 2]) & (NF[:, 0] != NF[:, 2])
    fid = np.nonzero(ok)[0]; NF = NF[ok]
    s = np.sort(NF, 1); _, first = np.unique(s, axis=0, return_index=True); first = np.sort(first)
    NF = NF[first]; fid = fid[first]
    # each output corner keeps the UV of the original face's corner -> no seams crossing islands
    VN = normals(NP, NF)
    cuv = UV[F[fid]].reshape(-1, 2); cpos = NF.reshape(-1)
    uq = np.round(cuv * 4096).astype(np.int64)
    k2 = (cpos * 8192 + uq[:, 0]) * 8192 + uq[:, 1]
    u2, first2, inv2 = np.unique(k2, return_index=True, return_inverse=True)
    return NP[cpos[first2]], cuv[first2], inv2.reshape(-1, 3), VN[cpos[first2]]


def normals(P, F):
    fn = np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]])
    N = np.zeros_like(P)
    for k in range(3): np.add.at(N, F[:, k], fn)
    l = np.linalg.norm(N, axis=1, keepdims=True); l[l == 0] = 1
    return N / l


def write(dst, P, N, UV, F, tex, size):
    if max(tex.size) > size: tex = tex.resize((size, size), Image.LANCZOS)
    o = io.BytesIO(); tex.save(o, 'JPEG', quality=82, optimize=True); jpg = o.getvalue()
    idt, ict = (np.uint16, 5123) if len(P) < 65536 else (np.uint32, 5125)
    parts = [P.astype(np.float32).tobytes(), N.astype(np.float32).tobytes(), UV.astype(np.float32).tobytes(), F.astype(idt).tobytes(), jpg]
    out = bytearray(); views = []
    for i, d in enumerate(parts):
        while len(out) % 4: out.append(0)
        v = {'buffer': 0, 'byteOffset': len(out), 'byteLength': len(d)}
        if i < 3: v['target'] = 34962
        elif i == 3: v['target'] = 34963
        views.append(v); out += d
    while len(out) % 4: out.append(0)
    P32 = P.astype(np.float32)
    j = {'asset': {'version': '2.0', 'generator': 'pm-map decimate'},
         'scene': 0, 'scenes': [{'nodes': [0]}], 'nodes': [{'mesh': 0, 'name': 'car'}],
         'meshes': [{'primitives': [{'attributes': {'POSITION': 0, 'NORMAL': 1, 'TEXCOORD_0': 2}, 'indices': 3, 'material': 0}]}],
         'materials': [{'pbrMetallicRoughness': {'baseColorTexture': {'index': 0}, 'metallicFactor': 0.25, 'roughnessFactor': 0.55}, 'doubleSided': True}],
         'textures': [{'source': 0, 'sampler': 0}], 'samplers': [{'magFilter': 9729, 'minFilter': 9987}],
         'images': [{'bufferView': 4, 'mimeType': 'image/jpeg'}],
         'accessors': [
             {'bufferView': 0, 'componentType': 5126, 'count': len(P), 'type': 'VEC3', 'min': P32.min(0).tolist(), 'max': P32.max(0).tolist()},
             {'bufferView': 1, 'componentType': 5126, 'count': len(P), 'type': 'VEC3'},
             {'bufferView': 2, 'componentType': 5126, 'count': len(P), 'type': 'VEC2'},
             {'bufferView': 3, 'componentType': ict, 'count': F.size, 'type': 'SCALAR'}],
         'bufferViews': views, 'buffers': [{'byteLength': len(out)}]}
    js = json.dumps(j, separators=(',', ':')).encode()
    while len(js) % 4: js += b' '
    glb = struct.pack('<III', 0x46546C67, 2, 12 + 8 + len(js) + 8 + len(out)) + struct.pack('<II', len(js), 0x4E4F534A) + js + struct.pack('<II', len(out), 0x004E4942) + bytes(out)
    open(dst, 'wb').write(glb)
    return len(glb)


if __name__ == '__main__':
    src, dst, target, size = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4])
    P, UV, F, tex = load(src)
    print('in', len(P), 'verts', len(F), 'tris')
    lo, hi = 20, 2000
    best = None
    for _ in range(12):
        c = (lo + hi) // 2
        NP, NU, NF, VN = cluster(P, UV, F, c, 48)
        if len(NF) > target: hi = c
        else: lo = c; best = (NP, NU, NF, VN, c)
        if hi - lo <= 1: break
    NP, NU, NF, VN, c = best
    sz = write(dst, NP, VN, NU, NF, tex, size)
    print('out cells', c, len(NP), 'verts', len(NF), 'tris', round(sz / 1e6, 2), 'MB')
