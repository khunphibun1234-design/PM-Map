import base64, json, sys, os, shutil
out = sys.argv[1]
b64 = lambda f: base64.b64encode(open(f, 'rb').read()).decode()
from PIL import Image
Image.open(f'{out}/splatmap_preview.png').convert('RGB').resize((1024,1024)).save(f'{out}/_splat_small.png', optimize=True)
s = open('gen/template_v2.html').read()
# small things stay inline; characters, Buddha model and photos are separate files in assets/ (loaded on demand)
s = s.replace('__ALBEDO__', b64(f'{out}/albedo_2048.jpg')).replace('__SPLAT__', b64(f'{out}/_splat_small.png')).replace('__LOGO__', b64('/home/claude/logo/logo_384.png')).replace('__PORTRAIT_L__', b64('/home/claude/site/portraits/left.jpg')).replace('__PORTRAIT_R__', b64('/home/claude/site/portraits/right.jpg')).replace('__PICK_BOY__', 'data:image/jpeg;base64,' + b64('/home/claude/site/portraits/pick_boy.jpg')).replace('__PICK_GIRL__', 'data:image/jpeg;base64,' + b64('/home/claude/site/portraits/pick_girl.jpg')).replace('__PICK_TEACHER_M__', 'data:image/jpeg;base64,' + b64('/home/claude/site/portraits/pick_teacher_m.jpg')).replace('__PICK_TEACHER_F__', 'data:image/jpeg;base64,' + b64('/home/claude/site/portraits/pick_teacher_f.jpg')).replace('__PICK_PARENT_M__', 'data:image/jpeg;base64,' + b64('/home/claude/site/portraits/pick_parent_m.jpg')).replace('__PICK_PARENT_F__', 'data:image/jpeg;base64,' + b64('/home/claude/site/portraits/pick_parent_f.jpg')).replace('__PAO_LOGO__', b64('/home/claude/site/pao_logo.png')).replace('__PORTRAIT_E__', b64('/home/claude/site/portraits/easel.jpg'))
s = s.replace('__HEIGHT__', b64(f'{out}/height_257.u16')).replace('__LAYOUT__', open(f'{out}/layout.json').read())
os.makedirs('dist/assets', exist_ok=True)
for src, dst in (('site/boy_new.glb', 'boy.glb'), ('site/girl.glb', 'girl.glb'), ('site/buddha.glb', 'buddha.glb'), ('site/teacher_m.glb', 'teacher_m.glb'), ('site/teacher_f.glb', 'teacher_f.glb'), ('site/parent_m.glb', 'parent_m.glb'), ('site/parent_f.glb', 'parent_f.glb'), ('site/cars/sedan.glb', 'car_sedan.glb'), ('site/cars/suv.glb', 'car_suv.glb'), ('site/cars/truck.glb', 'car_truck.glb'), ('site/cars/bus.glb', 'car_bus.glb')):
    shutil.copyfile(src, f'dist/assets/{dst}')
open('dist/index.html', 'w').write(s.replace('__INLINE_ASSETS__', '{}').replace('__B64__', 'false'))
# Claude artifact build (it cannot serve .glb files): page + photos as they are, models as base64 text files *.glb.txt
shutil.rmtree('dist_art', ignore_errors=True); os.makedirs('dist_art/assets/photos')
for dp, _, fs in os.walk('dist/assets'):
    for f in fs:
        rel = os.path.relpath(os.path.join(dp, f), 'dist/assets')
        if f.endswith('.glb'): open(f'dist_art/assets/{rel}.txt', 'w').write(b64(os.path.join(dp, f)))
        else: shutil.copyfile(os.path.join(dp, f), f'dist_art/assets/{rel}')
open('dist_art/index.html', 'w').write(s.replace('__INLINE_ASSETS__', '{}').replace('__B64__', 'true'))
print(round(os.path.getsize('dist/index.html')/1e6, 2), 'MB page +', round(sum(os.path.getsize(os.path.join(dp, f)) for dp, _, fs in os.walk('dist/assets') for f in fs)/1e6, 2), 'MB assets')
