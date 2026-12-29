"""The rooms and the film of a story, built from code. Runs inside Blender (story_make.py starts it):
  blender -b --factory-startup --python story_scene.py -- plan.json out_folder [stills]
Everything is made of simple shapes with an ink outline; the characters are flat pictures standing in the room and
take its light. No downloaded models, textures or add-ons. Metres; x right, y into the picture, z up."""
import json, math, os, random, sys, time
import bpy, bmesh
from mathutils import Matrix, Vector

BOLD = '/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf'
FONT = None
def lin(c): return tuple((v/255/12.92 if v/255<=.04045 else ((v/255+.055)/1.055)**2.4) for v in c)
MATS={}
def mat(c,rough=.75,grain=.10,stretch=(1,1,1),emit=0,metal=0):
    key=(c,rough,grain,stretch,emit,metal)
    if key in MATS: return MATS[key]
    m=bpy.data.materials.new('m'); m.use_nodes=True; nt=m.node_tree; b=nt.nodes['Principled BSDF']; L3=lin(c)
    b.inputs['Roughness'].default_value=rough; b.inputs['Metallic'].default_value=metal; b.inputs['Base Color'].default_value=(*L3,1)
    if grain:
        tc=nt.nodes.new('ShaderNodeTexCoord'); mp=nt.nodes.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value=stretch; nz=nt.nodes.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value=5; nz.inputs['Detail'].default_value=5
        r=nt.nodes.new('ShaderNodeValToRGB'); r.color_ramp.elements[0].position=.3; r.color_ramp.elements[1].position=.7
        r.color_ramp.elements[0].color=(*[v*(1-2.2*grain) for v in L3],1); r.color_ramp.elements[1].color=(*[min(1,v*(1+1.2*grain)) for v in L3],1)
        nt.links.new(tc.outputs['Object'],mp.inputs[0]); nt.links.new(mp.outputs[0],nz.inputs['Vector']); nt.links.new(nz.outputs[0],r.inputs[0]); nt.links.new(r.outputs[0],b.inputs['Base Color'])
    if emit: b.inputs['Emission Color'].default_value=(*L3,1); b.inputs['Emission Strength'].default_value=emit
    MATS[key]=m; return m
def ink():
    if 'ink' not in MATS:
        m=bpy.data.materials.new('ink'); m.use_nodes=True; nt=m.node_tree; e=nt.nodes.new('ShaderNodeEmission'); e.inputs[0].default_value=(*lin((38,32,44)),1); nt.links.new(e.outputs[0],nt.nodes['Material Output'].inputs[0]); m.use_backface_culling=True; m.use_backface_culling_shadow=True; MATS['ink']=m
    return MATS['ink']
def finish(o,m,line=.012,bev=.02,seg=3,smooth=False,par=None):
    o.data.materials.clear(); o.data.materials.append(m); o.data.materials.append(ink())
    if bev: b=o.modifiers.new('b','BEVEL'); b.width=bev; b.segments=seg; b.limit_method='ANGLE'
    if line: s=o.modifiers.new('o','SOLIDIFY'); s.thickness=line; s.offset=1; s.use_flip_normals=True; s.material_offset=1; s.use_rim=False
    for f in o.data.polygons: f.use_smooth=smooth
    if par: o.parent=par
    return o
def box(size,loc,m,rot=(0,0,0),line=.012,bev=.02,par=None):
    bpy.ops.mesh.primitive_cube_add(size=1,location=loc,rotation=rot); o=bpy.context.object; o.data.transform(Matrix.Diagonal((*size,1))); return finish(o,m,line,bev,par=par)
def cyl(r,h,loc,m,rot=(0,0,0),r2=None,line=.012,bev=.015,par=None,v=48):
    bpy.ops.mesh.primitive_cone_add(vertices=v,radius1=r,radius2=r if r2 is None else r2,depth=h,location=loc,rotation=rot); o=finish(bpy.context.object,m,line,bev,smooth=False,par=par)
    for f in o.data.polygons: f.use_smooth=abs(f.normal.z)<.9
    return o
def ball(r,loc,m,sc=(1,1,1),line=.012,par=None,seg=32):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=r,location=loc,segments=seg,ring_count=seg//2); o=bpy.context.object; o.data.transform(Matrix.Diagonal((*sc,1))); return finish(o,m,line,0,smooth=True,par=par)
def text(s,size,loc,m,rot=(math.pi/2,0,0),par=None,ext=.004):
    c=bpy.data.curves.new('t','FONT'); c.body=s; c.font=FONT; c.size=size; c.align_x='CENTER'; c.align_y='CENTER'; c.extrude=ext; o=bpy.data.objects.new('t',c); bpy.context.collection.objects.link(o); o.location=loc; o.rotation_euler=rot; c.materials.append(m)
    if par: o.parent=par
    return o
def empty(loc=(0,0,0)): o=bpy.data.objects.new('e',None); bpy.context.collection.objects.link(o); o.location=loc; return o
def light(kind,loc,power,c,to=None,size=.5,spot=60):
    d=bpy.data.lights.new('l',kind); d.energy=power; d.color=lin(c)
    if kind=='AREA': d.size=size
    elif kind=='SUN': d.angle=.06
    else: d.shadow_soft_size=size
    if kind=='SPOT': d.spot_size=math.radians(spot); d.spot_blend=.6
    o=bpy.data.objects.new('l',d); bpy.context.collection.objects.link(o); o.location=loc
    if to: o.rotation_euler=(Vector(to)-Vector(loc)).to_track_quat('-Z','Y').to_euler()
    return o
def card(path,w,h,loc,glow=.5,base=0,par=None):
    """A flat see-through picture that takes some of the room's light."""
    me=bpy.data.meshes.new('c'); me.from_pydata([(-w/2,0,-base),(w/2,0,-base),(w/2,0,h-base),(-w/2,0,h-base)],[],[(0,1,2,3)]); u=me.uv_layers.new()
    for l,c in zip(u.data,((0,0),(1,0),(1,1),(0,1))): l.uv=c
    o=bpy.data.objects.new('c',me); bpy.context.collection.objects.link(o); o.location=loc; m=bpy.data.materials.new('c'); m.use_nodes=True; nt=m.node_tree; b=nt.nodes['Principled BSDF']; b.inputs['Roughness'].default_value=1; b.inputs['Specular IOR Level'].default_value=0
    im=nt.nodes.new('ShaderNodeTexImage'); im.image=bpy.data.images.load(path,check_existing=False); im.extension='CLIP'
    nt.links.new(im.outputs[0],b.inputs['Emission Color']); b.inputs['Emission Strength'].default_value=glow
    half=nt.nodes.new('ShaderNodeMix'); half.data_type='RGBA'; half.inputs[0].default_value=1-glow; half.inputs[6].default_value=(0,0,0,1); nt.links.new(im.outputs[0],half.inputs[7]); nt.links.new(half.outputs[2],b.inputs['Base Color']); nt.links.new(im.outputs[1],b.inputs['Alpha']); me.materials.append(m); o['img']=im.image.name
    if par: o.parent=par
    return o
def shadow(x,y,z=.012,r=.42,a=.5):
    me=bpy.data.meshes.new('s'); n=40; me.from_pydata([(0,0,0)]+[(r*math.cos(2*math.pi*i/n),r*.45*math.sin(2*math.pi*i/n),0) for i in range(n)],[],[(0,i+1,(i+1)%n+1) for i in range(n)]); o=bpy.data.objects.new('s',me); bpy.context.collection.objects.link(o); o.location=(x,y,z)
    m=bpy.data.materials.new('s'); m.use_nodes=True; nt=m.node_tree; b=nt.nodes['Principled BSDF']; b.inputs['Base Color'].default_value=(0.01,.005,.015,1); b.inputs['Roughness'].default_value=1; b.inputs['Specular IOR Level'].default_value=0
    tc=nt.nodes.new('ShaderNodeTexCoord'); mp=nt.nodes.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value=(1/r,1/(r*.45),1); g=nt.nodes.new('ShaderNodeTexGradient'); g.gradient_type='SPHERICAL'; mu=nt.nodes.new('ShaderNodeMath'); mu.operation='MULTIPLY'; mu.inputs[1].default_value=a*1.6
    nt.links.new(tc.outputs['Object'],mp.inputs[0]); nt.links.new(mp.outputs[0],g.inputs[0]); nt.links.new(g.outputs[1],mu.inputs[0]); nt.links.new(mu.outputs[0],b.inputs['Alpha']); me.materials.append(m); o.visible_shadow=False; return o
def world(c,k): w=bpy.context.scene.world; w.use_nodes=True; b=w.node_tree.nodes['Background']; b.inputs[0].default_value=(*lin(c),1); b.inputs[1].default_value=k
WOOD=(168,108,66); CART=(214,164,108)
# ---- things
def carton(w,d,h,loc,label='chút xíu\nđồ ăn',flaps=False,par=None,rot=0,size=None):
    e=empty(loc); e.rotation_euler[2]=rot
    if par: e.parent=par
    m=mat(CART,.9,.07); t=.03
    if flaps:
        for s,l in (((w,t,h),(0,-d/2,h/2)),((w,t,h),(0,d/2,h/2)),((t,d,h),(-w/2,0,h/2)),((t,d,h),(w/2,0,h/2)),((w,d,t),(0,0,t))): box(s,l,m,bev=.004,par=e)
        for sx in (-1,1): box((w*.42,d,.02),(sx*(w/2+w*.17),0,h+w*.10),m,rot=(0,-sx*.55,0),bev=.004,par=e)
        box((w,.02,d*.4),(0,-d/2-d*.12,h-d*.13),m,rot=(-.6,0,0),bev=.004,par=e)
    else:
        box((w,d,h),(0,0,h/2),m,bev=.012,par=e); box((w*.16,d+.008,.004),(0,0,h+.004),mat((236,216,170),.4,.03),line=0,bev=0,par=e); box((w*.16,.004,h*.22),(0,-d/2-.003,h*.89),mat((236,216,170),.4,.03),line=0,bev=0,par=e)
    text(label,size or w*.21,(0,-d/2-(.021 if flaps else .005),h*.52),mat((70,44,36),.9,0),par=e)
    for sx in (-1,1): box((.10*w,.004,.03*w),(sx*w*.36,-d/2-.016,h*.10),mat((120,78,50),.9,0),line=0,bev=0,par=e)
    return e
def cooker(loc,body=(250,248,242),accent=(226,92,86),s=1,old=False,rice=True):
    e=empty(loc); e.scale=(s,)*3; b=mat(body,.35,.03); a=mat(accent,.4,.03); g=mat((70,74,90),.5,.03)
    cyl(.27,.05,(0,0,.025),g,par=e); cyl(.30,.34,(0,0,.21),b,bev=.05,par=e); cyl(.306,.05,(0,0,.33),a,bev=.01,par=e); cyl(.275,.02,(0,0,.385),mat((190,194,202),.3,0,metal=.6),line=0,par=e)
    for sx in (-1,1): box((.07,.13,.05),(sx*.325,0,.28),g,par=e)
    box((.17,.03,.13),(0,-.295,.15),g,bev=.015,par=e); d=ball(.018,(-.04,-.318,.15),mat((255,90,70) if not old else (90,90,90),.4,0,emit=0 if old else 3),line=0,par=e); ball(.018,(.04,-.318,.15),mat((110,220,120),.4,0),line=0,par=e)
    hinge=empty((0,.28,.40)); hinge.parent=e
    lid=ball(.30,(0,-.28,0),b,sc=(1,1,.42),par=hinge)
    bpy.context.view_layer.objects.active=lid
    bm=bmesh.new(); bm.from_mesh(lid.data); bmesh.ops.bisect_plane(bm,geom=bm.verts[:]+bm.edges[:]+bm.faces[:],plane_co=(0,0,0),plane_no=(0,0,-1),clear_outer=True); bmesh.ops.holes_fill(bm,edges=bm.edges[:],sides=99); bm.to_mesh(lid.data); bm.free()
    for f in lid.data.polygons: f.use_smooth=abs(f.normal.z)<.999
    cyl(.27,.012,(0,-.28,-.008),mat((206,210,218),.3,0,metal=.3),line=0,bev=0,par=hinge); box((.13,.06,.05),(0,-.28,.14),g,par=hinge)
    rg = empty(); rg.parent = e
    if rice:
        random.seed(4); r=mat((255,252,242),.6,0); cyl(.245,.004,(0,0,.398),mat((92,94,106),.35,.05,metal=.4),line=0,bev=0,par=e)
        ball(.255,(0,0,.365),r,sc=(1,1,.38),line=0,par=rg); bpy.ops.mesh.primitive_uv_sphere_add(radius=.0125,segments=8,ring_count=6); g0=bpy.context.object; g0.data.materials.append(r); g0.data.transform(Matrix.Diagonal((.7,1.5,.7,1)))
        for i in range(620):
            an,rr=random.uniform(0,6.283),.25*math.sqrt(random.random()); o=bpy.data.objects.new('r',g0.data); bpy.context.collection.objects.link(o); o.parent=rg; o.location=(rr*math.cos(an),rr*math.sin(an),.365+.097*math.sqrt(max(0,1-(rr/.255)**2))); o.rotation_euler=[random.uniform(0,3) for _ in range(3)]
        g0.location=(0,0,-50)
    return e, hinge
def bchung(loc,par=None,s=1):
    e=empty(loc); e.scale=(s,)*3
    if par:e.parent=par
    box((.34,.34,.13),(0,0,.065),mat((78,132,70),.6,.12,(1,8,1)),bev=.02,par=e)
    for q in (-.08,.08): box((.355,.022,.142),(0,q,.065),mat((232,214,160),.7,0),line=0,bev=.004,par=e); box((.022,.355,.144),(q,0,.065),mat((232,214,160),.7,0),line=0,bev=.004,par=e)
    return e
def plant(loc,s=1,c=(84,150,96)):
    cyl(.13*s,.22*s,(loc[0],loc[1],loc[2]+.11*s),mat((206,112,78),.8),r2=.17*s); random.seed(2)
    for i in range(9): a=i*2.4; ball(.13*s,(loc[0]+.13*s*math.cos(a)*(i%3)/2,loc[1]+.10*s*math.sin(a)*(i%3)/2,loc[2]+(.33+.055*i)*s),mat(c,.8,.12))
def bowls(loc,n=3,c=(96,150,210)):
    for i in range(n): cyl(.06,.055,(loc[0],loc[1],loc[2]+.03+i*.045),mat(c if i%2==0 else (250,246,236),.4,.03),r2=.105,bev=.008)
def pot(loc,r,c): cyl(r,r*1.1,(loc[0],loc[1],loc[2]+r*.55),mat(c,.35,.04,metal=.3)); cyl(r*1.04,.03,(loc[0],loc[1],loc[2]+r*1.12),mat(c,.35,.04,metal=.3)); ball(.03,(loc[0],loc[1],loc[2]+r*1.2),mat((60,50,50)))
def walls(c,trim,w=5.4,d=1.9,h=6,planks=False):
    m=mat(c,.9,.05,(1.5,1.5,1.5)); box((w,.1,h),(0,d,h/2),m,line=0,bev=0)
    for sx in (-1,1): box((.1,6,h),(sx*w/2,d-3,h/2),m,line=0,bev=0)
    box((w,.05,.16),(0,d-.06,.08),mat(trim,.6),bev=.01)
    if planks:
        for i in range(int(w/.36)+1): box((.012,.02,h),(-w/2+i*.36,d-.05,h/2),mat(tuple(int(v*.72) for v in c),.9,0),line=0,bev=0)
def floor(c,w=6,d0=-5,d1=1.95,tile=False):
    random.seed(1); box((w,d1-d0,.1),(0,(d0+d1)/2,-.075),mat(tuple(int(v*.45) for v in c),.9,0),line=0,bev=0)
    if tile:
        q=.5
        for i in range(int(w/q)):
            for j in range(int((d1-d0)/q)): f=random.uniform(.94,1.03)*(1 if (i+j)%2 else .82); box((q-.012,q-.012,.05),(-w/2+q*(i+.5),d1-q*(j+.5),-.025),mat(tuple(min(255,int(v*f/4)*4) for v in c),.35,.03),line=0,bev=.006)
    else:
        for i in range(int(w/.24)):
            y=d1-random.uniform(0,1.5); x=-w/2+.24*(i+.5); top=d1
            while top>d0:
                bot=max(d0,y); f=random.choice((.86,.93,1,1.06)); 
                if top-bot>.05: box((.232,top-bot-.008,.05),(x,(top+bot)/2,-.025),mat(tuple(min(255,int(v*f)) for v in c),.5,.12,(6,.7,1)),line=0,bev=.005)
                top=bot; y=bot-random.choice((1.4,1.8,2.2))
def window(x,z,day,w=1.25,h=1.35,y=1.84):
    sky=(120,190,236) if day else (38,46,104); f=mat((250,244,230) if day else (150,98,64),.6)
    box((w,.02,h),(x,y,z),mat(sky,1,0,emit=.7),line=0,bev=0)
    if day:
        for dx,dz,r in ((-.2,.2,.13),(-.05,.24,.17),(.13,.2,.12)): ball(r,(x+dx,y-.02,z+dz),mat((255,255,255),1,0,emit=.8),sc=(1,.05,.8),line=0)
    else:
        ball(.13,(x+w*.27,y-.03,z+h*.27),mat((255,236,170),1,0,emit=1.0),sc=(1,.05,1),line=0); random.seed(7)
        for i in range(8):
            bw,bh=random.uniform(.13,.2),random.uniform(.25,.62); bx=x-w/2+.08+i*(w-.12)/8; box((bw,.012,bh),(bx,y-.022,z-h/2+bh/2),mat((24,26,60),1,0,emit=.35),line=0,bev=0)
            for k in range(4): box((.03,.008,.035),(bx+random.uniform(-.045,.045),y-.034,z-h/2+random.uniform(.05,bh-.05)),mat((255,214,120),1,0,emit=1.8),line=0,bev=0)
        for i in range(16): ball(.008,(x+random.uniform(-w/2,w/2),y-.02,z+random.uniform(.0,h/2)),mat((255,255,255),1,0,emit=2.5),line=0,seg=8)
    for dx in (-w/2,0,w/2): box((.06,.09,h+.1),(x+dx,y-.03,z),f,bev=.01)
    for dz in (-h/2,0,h/2): box((w+.1,.09,.06),(x,y-.03,z+dz),f,bev=.01)
    box((w+.25,.2,.05),(x,y-.09,z-h/2-.05),f,bev=.01)
def coach(loc,load=False):
    e=empty(loc); R=mat((214,74,64),.35,.03); C=mat((252,240,214),.35,.03); G=mat((255,226,150),.2,0,emit=.9); K=mat((40,38,50),.6,.02)
    box((4.6,1.5,.75),(0,0,.75),R,bev=.10,par=e,line=.02); box((4.5,1.46,.95),(-.02,0,1.55),C,bev=.14,par=e,line=.02); box((4.62,1.53,.09),(0,0,1.10),mat((250,196,80),.4,0),line=0,par=e)
    for i in range(5): box((.62,.03,.52),(-1.75+i*.76,-.735,1.60),G,bev=.05,par=e)
    box((.03,1.2,.62),(2.23,0,1.58),mat((150,190,220),.15,0,emit=.25),bev=.05,par=e); box((.42,.04,1.15),(1.92,-.745,1.12),mat((120,160,190),.2,0,emit=.25),bev=.03,par=e)
    for x in (-1.45,1.35): [ (cyl(.33,.2,(x,y,.33),K,rot=(math.pi/2,0,0),par=e),cyl(.15,.22,(x,y,.33),mat((190,194,204),.3,0,metal=.5),rot=(math.pi/2,0,0),par=e)) for y in (-.68,.68)]
    for y in (-.5,.5): ball(.10,(2.3,y,.72),mat((255,244,200),1,0,emit=9),sc=(.4,1,1),par=e)
    text('XE KHÁCH',.2,(-.55,-.765,.80),mat((255,246,220),.6,0),par=e)
    if load: carton(1.15,1.0,1.35,(-.6,0,2.05),par=e); [box((.05,1.04,1.40),(-.6+q,0,2.73),mat((60,90,150),.6,0),line=0,bev=.01,par=e) for q in (-.42,.42)]
    return e

# ---- the rooms. A: warm orange, green rug. B: teal, yellow rug.
LOOK = {
    'A': dict(day=(250,214,158), night=(206,136,92), floor=(206,150,100), trim=(140,88,58), rug=(92,140,122), ring=(240,214,160), cloth=(232,120,72), unit=(104,150,140)),
    'B': dict(day=(190,226,218), night=(74,138,144), floor=(178,146,106), trim=(110,84,60), rug=(226,186,84), ring=(250,240,214), cloth=(47,143,157), unit=(214,196,160)),
}
def lamp(x,y,z,c,power=105):
    cyl(.012,3.6-z,(x,y,z+.1+(3.6-z)/2),mat((40,34,40)),line=0,bev=0); cyl(.26,.2,(x,y,z),mat(c,.5),r2=.07); ball(.08,(x,y,z-.08),mat((255,226,160),1,0,emit=9),line=0); light('POINT',(x,y-.15,z-.22),power,(255,206,140),size=.12)
def inside(day,sun=(-1.4,3,.0)):
    if day: world((190,214,255),.50); light('SUN',(0,0,5),2.3,(255,236,200),to=sun); light('AREA',(-1.6,-3,3),80,(255,240,220),to=(0,0,1),size=2.5)
    else: world((70,76,140),.45); light('AREA',(-1.9,-2.6,2.7),75,(255,216,176),to=(0,.3,1),size=2); light('AREA',(-1.2,1.6,1.9),26,(120,150,255),to=(-.6,-1,.4),size=1.1)
def frame(x,z,w,h,c,y=1.83):
    box((w,.03,h),(x,y,z),mat((250,244,228),.9,.02),bev=.005); ball(w*.26,(x,y-.03,z+h*.08),mat(c,.9,0),sc=(1,.1,1),line=.006); box((w*.6,.01,.03),(x,y-.02,z-h*.32),mat((120,100,90)),line=0,bev=0)
def rug(k): cyl(1.25,.025,(0,.1,.012),mat(k['rug'],.95,.1),line=.008,v=64); cyl(1.05,.03,(0,.1,.014),mat(k['ring'],.95,.1),line=0,v=64); cyl(.92,.034,(0,.1,.016),mat(k['rug'],.95,.1),line=0,v=64)
def table(): box((1.75,.8,.07),(0,.05,.62),mat((176,110,64),.45,.12,(1,8,1)),bev=.03); [box((.08,.08,.6),(x,y,.3),mat((140,84,50),.6,.12)) for x in (-.77,.77) for y in (-.25,.35)]

def nha(k,day):
    walls(k['day'] if day else k['night'],k['trim']); floor(k['floor']); window(-1.15,1.75,day); rug(k); u=mat(k['unit'],.6)
    box((1.7,.55,.85),(1.55,1.55,.425),u); box((1.8,.62,.06),(1.55,1.53,.88),mat(WOOD,.5,.12,(1,8,1)))
    for i in (-1,0,1): box((.5,.02,.6),(1.55+i*.55,1.265,.42),mat(tuple(min(255,v+18) for v in k['unit']),.6),bev=.015); ball(.022,(1.55+i*.55+.17,1.24,.6),mat((236,190,90),.3,0,metal=.6))
    pot((1.95,1.55,.91),.16,(206,92,76)); box((1.6,.26,.045),(1.55,1.75,1.75),mat(WOOD,.5,.12,(1,8,1))); bowls((1.1,1.72,1.77),4); bowls((1.42,1.72,1.77),3,(228,120,96))
    for i,c in enumerate(((232,180,80),(200,84,70),(120,160,90))): cyl(.065,.17,(1.75+i*.19,1.72,1.86),mat(c,.35)); cyl(.055,.04,(1.75+i*.19,1.72,1.965),mat((90,60,44)))
    plant((-2.15,1.3,0),1.5); frame(.25,2.15,.5,.62,k['cloth']); inside(day)
    if not day:
        lamp(.55,.35,2.42,k['cloth'])
        for i in range(17): ball(.026,(-2.6+i*.325,1.78,2.92-.10*math.sin((i%6)/5*math.pi)),mat(((255,216,120),(255,150,110),(170,226,160))[i%3],1,0,emit=5),line=0,seg=12)
def bep(k,day):
    walls((132,170,132) if not day else (196,220,176),(96,72,50),w=6.2,planks=True); floor((196,112,82),w=7,tile=True); window(-1.55,1.85,day,1.1,1.2)
    box((2.3,.6,.86),(1.35,1.5,.43),mat((150,98,62),.6,.12,(1,8,1))); box((2.4,.66,.07),(1.35,1.48,.89),mat((236,226,206),.4,.04)); box((.7,.45,.09),(1.75,1.45,.97),mat((70,72,84),.4)); pot((1.75,1.42,1.02),.24,(196,200,210)); pot((.75,1.5,.93),.15,(222,150,70)); box((2.0,.28,.05),(1.3,1.72,1.85),mat(WOOD,.5,.12,(1,8,1)))
    for i,c in enumerate(((200,84,70),(236,186,84),(120,150,80),(222,130,90),(240,230,200))): cyl(.085,.22,(.55+i*.33,1.70,1.99),mat(c,.35)); cyl(.075,.05,(.55+i*.33,1.70,2.12),mat((90,60,44)))
    for i in range(4): ball(.055,(-.35+(i%2)*.06,1.72,2.35-.10*i),mat((246,236,232),.7),sc=(1,1,1.1))
    cyl(.008,.5,(-.32,1.72,2.55),mat((190,160,110)),line=0,bev=0); plant((-2.5,1.2,0),1.3); inside(day)
    if not day: lamp(-.3,.7,2.55,(250,206,96),110); light('AREA',(2.2,-3,2.6),60,(255,224,190),to=(0,.2,1.1),size=2)
def phongngu(k,day):
    wall=tuple(int(a*.6+b*.4) for a,b in zip(k['night'],(120,110,190))) if not day else k['day']; walls(wall,k['trim']); floor(k['floor']); window(-1.3,1.8,day,1.15,1.25); rug(k); c=mat(k['cloth'],.95,.08,(2,2,2)); w=mat(WOOD,.5,.12,(1,6,1))
    box((2.1,.10,1.15),(1.0,1.80,.57),w,bev=.05); box((2.0,.85,.24),(1.0,1.36,.28),mat((250,244,228),.9,.03),bev=.05); box((2.04,.88,.20),(1.0,1.34,.42),c,bev=.08); box((2.06,.89,.05),(1.0,1.34,.49),mat(k['ring'],.95,.04),line=.008,bev=.02)
    for x in (.45,1.45): ball(.27,(x,1.60,.62),mat((255,252,244),.95,.03),sc=(1.2,.55,.55))
    box((.42,.4,.5),(-.32,1.6,.25),w); cyl(.012,.18,(-.32,1.6,.58),mat((60,50,60)),line=0); cyl(.13,.15,(-.32,1.6,.73),mat((255,214,120),.6,0,emit=0 if day else 1.4),r2=.085); frame(1.0,2.0,.55,.42,k['rug']); inside(day)
    if not day: light('POINT',(-.32,1.35,.95),42,(255,200,130),size=.12); light('AREA',(2.2,-2.6,2.5),45,(170,150,255),to=(0,.3,1),size=2)
def vanphong(k,day):
    walls((168,204,216) if day else (96,128,158),(120,130,140),w=6.2); floor((150,164,176),w=7,tile=True); window(-1.3,1.8,day,1.7,1.25); w=mat((216,180,130),.5,.1,(1,8,1)); d=mat((46,50,66),.45,.02)
    for x in (-1.75,1.55):
        box((1.6,.7,.06),(x,1.35,.74),w); [box((.06,.6,.7),(x+s*.74,1.35,.36),mat((190,196,206),.5)) for s in (-1,1)]; box((.72,.04,.44),(x,1.45,1.12),d,bev=.02); box((.65,.01,.37),(x,1.425,1.12),mat((130,206,236),.3,0,emit=.8),line=0,bev=0); box((.08,.05,.16),(x,1.47,.84),d); box((.5,.16,.02),(x,1.18,.78),mat((240,240,240),.5))
        for i,c in enumerate(((226,110,90),(250,200,90),(110,170,150))): box((.06,.22,.28),(x-.62+i*.07,1.45,.91),mat(c,.7,.03),line=.007,bev=.008)
    x=.45; box((1.0,.04,.7),(x+.75,1.83,2.0),mat((226,190,146),.95,.06)); [box((.18,.012,.18),(x+.42+(i%3)*.32,1.80,2.14-(i//3)*.28),mat(c,.9,0),line=.005,bev=0) for i,c in enumerate(((255,216,77),(255,143,176),(143,224,200),(255,255,255),(255,216,77)))]
    for x in (-1.1,1.1): box((1.1,.2,.05),(x,.5,2.95),mat((250,250,244),1,0,emit=5),line=.008); light('AREA',(x,.4,2.88),12 if day else 52,(240,246,255),to=(x*.6,.1,0),size=1.0)
    plant((2.65,1.2,0),1.4); inside(day)
def lop(k,day):
    walls((236,232,196) if day else (120,130,150),(120,150,120),w=6.4); floor((196,150,106),w=7); box((3.0,.05,1.25),(.35,1.83,1.85),mat((150,98,62),.6,.1),bev=.015); box((2.86,.02,1.12),(.35,1.80,1.85),mat((48,104,84),.95,.08),line=0,bev=0); text('Hôm nay: kiểm tra',.19,(.2,1.785,2.14),mat((240,244,236),1,0,emit=.25)); box((2.0,.01,.018),(.2,1.785,1.96),mat((240,244,236),1,0),line=0,bev=0)
    for i in range(3): box((.9-.2*i,.01,.022),(-.35,1.785,1.75-.14*i),mat((214,226,214),1,0),line=0,bev=0)
    window(-2.15,1.85,day,.95,1.2); w=mat((206,150,92),.5,.12,(1,8,1)); m=mat((90,110,130),.5)
    for x in (-1.85,1.85):
        for y in (1.05,-.35): box((.95,.42,.05),(x,y,.68),w); [cyl(.02,.66,(x+a*.42,y+b*.16,.34),m,v=10,line=.006) for a in (-1,1) for b in (-1,1)]; box((.9,.26,.04),(x,y-.5,.40),w); [cyl(.02,.38,(x+a*.40,y-.5+b*.09,.19),m,v=10,line=.006) for a in (-1,1) for b in (-1,1)]
    cyl(.17,.05,(1.95,1.82,2.75),mat((250,250,244),.5),rot=(math.pi/2,0,0)); box((.014,.01,.11),(1.95,1.78,2.79),mat((40,34,44)),line=0,bev=0); box((.08,.01,.014),(1.98,1.78,2.75),mat((40,34,44)),line=0,bev=0); inside(day)
    if not day: light('AREA',(0,-.4,3.2),130,(240,246,255),to=(0,.2,0),size=2)
def quan(k,day):
    walls((250,206,120) if day else (206,140,84),(120,80,56),w=6.2); floor((204,196,186),w=7,tile=True); box((2.2,.6,.95),(1.5,1.45,.47),mat((190,200,206),.35,.03)); box((2.3,.66,.05),(1.5,1.43,.97),mat((226,230,234),.3,.02)); pot((1.0,1.42,1.0),.27,(200,204,212)); pot((1.75,1.42,1.0),.2,(200,204,212)); bowls((2.25,1.4,1.0),6)
    box((1.9,.04,.8),(-1.25,1.83,2.05),mat((196,60,52),.7,.05)); text('PHỞ · BÚN · CƠM',.19,(-1.25,1.80,2.2),mat((255,232,150),.8,0)); text('mời vô ngồi',.14,(-1.25,1.80,1.88),mat((255,246,220),.8,0)); red=mat((214,72,62),.5,.03); blue=mat((60,120,190),.5,.03)
    for x,c in ((-2.0,red),(2.1,blue)): box((.75,.6,.05),(x,.55,.46),c); [cyl(.025,.44,(x+a*.3,.55+b*.22,.22),c,v=10,line=.006) for a in (-1,1) for b in (-1,1)]; cyl(.17,.26,(x-.05,-.05,.13),c,r2=.13)
    cyl(.05,.2,(-1.95,.6,.58),mat((226,120,60),.4)); inside(day); lamp(0,.9,2.6,(214,72,62),40 if day else 110)
    if not day: light('AREA',(2.2,-3,2.6),60,(255,224,190),to=(0,.2,1.1),size=2)
def houses(day,y,seed,c):
    random.seed(seed)
    for i in range(9):
        bw,bh=random.uniform(1.5,2.1),random.uniform(3,6.2); bx=-8+i*2.0; f=random.uniform(.85,1.1); box((bw,.6,bh),(bx,y+.3,bh/2),mat(tuple(min(255,int(v*f/4)*4) for v in c),.9,.04,emit=0 if day else .1),line=.02)
        for r in range(int(bh/.95)):
            for q in (-1,1): on=random.random()<.6 and not day; box((.42,.03,.5),(bx+q*bw*.24,y-.01,.7+r*.95),mat((255,206,120) if on else (150,190,214) if day else (52,56,96),.5,0,emit=1.5 if on else 0),line=.008,bev=0)
def sky(day):
    box((90,.1,40),(0,27,14),mat((120,192,240) if day else (34,40,98),1,0,emit=.72 if day else .7),line=0,bev=0)
    if day: [ball(r,(x+dx,25,z),mat((255,255,255),1,0,emit=.9),sc=(1,.2,.7),line=0) for x,z in ((-6,9),(2,11),(8,8.5)) for dx,r in ((-.9,.7),(0,1.0),(1,.7))]
    else: ball(.9,(4.5,25,10),mat((255,238,178),1,0,emit=1.05),line=0); random.seed(3); [ball(.05,(random.uniform(-14,14),26,random.uniform(5,18)),mat((255,255,255),1,0,emit=3),line=0,seg=8) for _ in range(50)]
def duong(k,day):
    sky(day); houses(day,6.5,5,(232,196,150) if day else (52,52,104)); box((30,4.4,.1),(0,4.2,-.12),mat((120,122,134) if day else (62,64,92),.8,.1),line=0,bev=0); [box((.9,.12,.012),(-9+i*1.8,4.2,-.06),mat((244,236,210),.8,0),line=0,bev=0) for i in range(11)]; box((30,.22,.14),(0,2.1,-.01),mat((190,190,196) if day else (110,112,140),.8)); random.seed(2)
    for i in range(-7,8):
        for j in range(9): f=random.uniform(.9,1.05); c=(196,186,176) if day else (104,104,140); box((.62,.74,.06),(i*.635,1.6-j*.755,-.03),mat(tuple(int(v*f/4)*4 for v in c),.8,.07),line=0,bev=.01)
    p=mat((58,62,84),.5,.02); cyl(.05,3.0,(2.05,1.3,1.5),p,r2=.035); box((.6,.06,.06),(1.78,1.3,3.0),p); cyl(.17,.12,(1.52,1.3,2.95),p,r2=.06); ball(.11,(1.52,1.3,2.87),mat((255,232,160),1,0,emit=.6 if day else 9),sc=(1,1,.7),line=0); x=-1.85
    box((1.3,.7,.86),(x,1.35,.43),mat(WOOD,.6,.12,(6,1,1))); box((1.4,.8,.06),(x,1.33,.89),mat((250,240,220),.5,.03)); [cyl(.025,1.4,(x+s*.6,1.05,1.55),p,v=12,line=.008) for s in (-1,1)]; [box((.2,.95,.03),(x-.6+i*.2,1.2,2.25),mat(k['cloth'] if i%2 else (255,246,226),.9,.03),rot=(.38,0,0),line=.008) for i in range(7)]; [cyl(.08,.2,(x-.3+i*.28,1.2,1.02),mat(c,.35)) for i,c in enumerate(((236,96,72),(250,196,70),(120,176,92)))]
    if day: world((196,216,255),.45); light('SUN',(0,0,9),2.3,(255,238,206),to=(-2.6,4.2,.5)); light('AREA',(1.5,-5,4),110,(255,246,230),to=(0,1,1),size=3)
    else: world((70,82,168),.7); light('AREA',(-2.4,-5,3.6),130,(200,196,255),to=(0,1,1),size=3); light('SPOT',(1.52,1.3,2.8),420,(255,214,140),to=(1.0,.2,0),size=.12,spot=88); light('POINT',(x,.9,1.9),40,(255,206,140),size=.1); light('AREA',(2.6,-3.5,2.6),60,(255,214,170),to=(0,.2,1),size=2)
def benxe(k,day):
    world((44,50,110) if not day else (190,220,255),.55 if not day else .75); sky(day); houses(day,9,3,(38,42,86) if not day else (214,206,190)); box((30,14,.1),(0,1,-.06),mat((92,92,112) if not day else (170,168,172),.7,.12),line=0,bev=0); box((14,.3,.12),(0,1.1,.06),mat((180,178,184),.8)); c=coach((-.9,2.1,0)); c.scale=(1.35,)*3
    for x in (-3.0,3.1): cyl(.07,3.6,(x,.9,1.8),mat((80,120,130),.5))
    box((8,2.2,.12),(0,.9,3.75),mat((74,126,134),.6)); box((2.4,.1,.55),(1.2,-.25,3.62),mat((240,196,80),.5,.03)); text('BẾN XE',.4,(1.2,-.32,3.62),mat((60,40,50),.8,0))
    for x in (-1.6,1.4): box((1.1,.12,.06),(x,.2,3.62),mat((255,250,226),1,0,emit=8 if not day else 2),line=0); light('AREA',(x,0,3.5),120 if not day else 60,(255,236,200),to=(x,-.4,0),size=1.0)
    light('AREA',(2.6,-4.4,2.9),130,(255,214,170) if not day else (255,244,226),to=(0,0,1),size=2); light('AREA',(-4,-1,3),70,(120,150,255) if not day else (220,232,255),to=(0,0,1),size=1.5)
    if day: light('SUN',(0,0,9),1.6,(255,238,206),to=(-2.6,4.2,.5))
def trenduong(k,day,an):
    world((40,48,112) if not day else (196,224,255),.8); g=(52,92,84) if not day else (124,184,112); sky(day); box((60,3.4,.1),(0,0,-.05),mat((74,74,94) if not day else (140,140,150),.8,.1),line=0,bev=0); [box((60,d,.1),(0,y,-.08),mat(g,1,.12),line=0,bev=0) for d,y in ((20,11),(8,-5.6))]
    c=coach((0,.3,0)); an.append(lambda t,s:(setattr(c,'location',(0,.3,.03*abs(math.sin(t*13)))),setattr(c,'rotation_euler',(0,.012*math.sin(t*9),0)))); mv=empty(); far=empty(); random.seed(5)
    for i in range(12): box((.8,.12,.012),(-14+i*2.6,-1.05,.006),mat((240,232,210),.8,0),line=0,bev=0,par=mv)
    for i in range(9): x=-16+i*4.1; cyl(.09,.8,(x,3.3,.4),mat((96,64,50)),par=mv); [cyl(.75-.17*q,1.0,(x,3.3,1.1+.55*q),mat((54,112,92) if not day else (74,150,96),.9,.1),r2=.04,par=mv) for q in range(3)]
    for i in range(8): r=random.uniform(3.5,5.5); ball(r,(-20+i*6,17+random.uniform(0,3),-1.4),mat((40,62,96) if not day else (120,176,150),1,.08),sc=(1.3,.6,1),line=.03,par=far)
    an.append(lambda t,s:(setattr(mv,'location',(-7.5*t,0,0)),setattr(far,'location',(-.5*t,0,0))))
    if day: light('SUN',(0,0,9),2.8,(255,238,206),to=(-2.6,4.2,.5))
    else: light('SPOT',(3.2,.3,.95),900,(255,232,180),to=(9,.3,0),size=.1,spot=50)
    light('AREA',(-4,-7,6),760 if not day else 260,(190,200,255) if not day else (255,248,236),to=(0,0,1.5),size=4); light('AREA',(3,-6,3),140,(255,216,170),to=(0,0,1.5),size=2)
ROOMS=dict(nha=nha,bep=bep,phongngu=phongngu,vanphong=vanphong,lop=lop,quan=quan,duong=duong,benxe=benxe)

# ---- one shot
clamp=lambda q:max(0,min(1,q))
ease=lambda q:(lambda q:q*q*(3-2*q))(clamp(q))
back=lambda x:1+2.7*(x-1)**3+1.7*(x-1)**2
def thing(p,n,an,folder):
    """One thing of the story: a solid one, or its drawing standing in the room."""
    at=Vector((p['x'],p['y'],p['z'])); k=p['size']; w,h=p['w'],p['h']; hinge=None
    if p['what']=='thung': o=carton(w,w*(.76 if w<1 else .5),h,at,p['text'],size=min(w*.2,1.5*w/max(4,max((len(r) for r in p['text'].split('\n')),default=4))),rot=.10*(-1)**n if w<1 else 0)
    elif p['what']=='banhchung': o=bchung(at,s=k)
    elif p['what']=='noicom':
        o,hinge=cooker(at,s=k,rice=p['state']=='mo')
        if p['state']=='mo':
            hinge.rotation_euler=(-1.75,0,0)
            if p.get('img'): q=card(os.path.join(folder,p['img']),.34,.34,(0,-.45,-.018),glow=.35,par=hinge); q.rotation_euler=(-math.pi/2,math.pi,0)
    else:
        o=card(os.path.join(folder,p['img']),p['iw'],p['ih'],at,glow=.42,base=p['base']); o['flat']=True
        if p['on']=='floor' and p['move'] not in ('fly','fall'): shadow(at.x,at.y-.02,at.z+.004,r=w*.55,a=.45)
    s0=o.scale.copy(); mv=p['move']; late=.10*n
    if mv=='none': return o
    def f(t,s):
        t-=late; q=clamp(t/.5); wob=.14*math.exp(-8*max(0,t-.5))*math.cos(22*(t-.5)) if t>.5 else 0
        if mv=='pop': o.scale=s0*max(.001,back(clamp(t/.28)))
        elif mv=='fly': o.scale=Vector((s0.x*(1+wob),s0.y*(1+wob),s0.z*(1-wob)))*max(.001,min(1,q*5)); o.location=Vector((at.x*q,.4+(at.y-.4)*q,1.4+(at.z-1.4)*q+3.2*q*(1-q)))
        elif mv=='fall': o.location=at+Vector((0,0,2.8*(1-q*q))); o.scale=Vector((s0.x*(1+wob),s0.y,s0.z*(1-wob)))
        elif mv=='rise': o.location=at-Vector((0,0,(h+.1)*(1-ease(t/1.1))))
        elif mv=='shake': o.location=at+Vector((.018*math.sin(t*47),0,.012*abs(math.sin(t*31))))
    an.append(f); return o
def build(s,plan,folder):
    k=LOOK[plan['account']]; day=s['time']=='day'; an=[]; faces=[]
    trenduong(k,day,an) if s['place']=='trenduong' else ROOMS[s['place']](k,day)
    if s['table']: table()
    if s['rain']:
        random.seed(9); drops=[(cyl(.006,.34,(0,0,-9),mat((200,220,255),.3,0,emit=.9),line=0,bev=0,v=6),random.uniform(-3.4,3.4),random.uniform(-.7,2.8),random.uniform(0,4.6),random.uniform(7,9)) for _ in range(150)]
        an.append(lambda t,s:[setattr(o,'location',(x,y,4.6-(z+v*t)%4.6)) for o,x,y,z,v in drops])
    for n,p in enumerate(s['props']):
        o=thing(p,n,an,folder)
        if o.get('flat'): faces.append(o)
    for a in s['actors']:
        o=card(os.path.join(folder,a['img']%(round(s['start']*plan['fps'])//plan['step']*plan['step'])),1.8,2.0,(a['x'],a['y'],a['z']),glow=.5 if day else .62,base=.15); sh=shadow(a['x'],a['y']-.02,a['z']+.012 if s['table'] else a['z']-.004 if a['z'] else .012)
        if s['table']: box((.75,.42,a['z']-.05),(a['x'],a['y']+.02,(a['z']-.05)/2+.03),mat((214,150,84),.5,.12,(1,8,1)))
        s.setdefault('cards',[]).append((a,o,sh)); faces.append(o)
    return an,faces
def film(s,plan,folder,out,stills):
    global FONT
    bpy.ops.wm.read_factory_settings(use_empty=True); MATS.clear(); FONT=bpy.data.fonts.load(BOLD); sc=bpy.context.scene; sc.world=bpy.data.worlds.new('w'); r=sc.render; e=sc.eevee; fps,step=plan['fps'],plan['step']
    r.engine='BLENDER_EEVEE'; r.resolution_x,r.resolution_y=1080,1920; r.resolution_percentage=30 if stills else 100; r.image_settings.file_format='PNG'; r.image_settings.compression=15
    e.taa_render_samples=8 if stills else plan['samples']; e.use_raytracing=True; e.use_shadows=True; e.shadow_ray_count=1; e.shadow_step_count=6; sc.view_settings.view_transform='Standard'
    an,faces=build(s,plan,folder); cd=bpy.data.cameras.new('c'); cam=bpy.data.objects.new('c',cd); sc.collection.objects.link(cam); sc.camera=cam; cd.sensor_fit='VERTICAL'; cd.sensor_height=36; cd.clip_end=200; cd.dof.use_dof=s['place']!='trenduong'; cd.dof.aperture_fstop=2.4
    f0,f1=round(s['start']*fps),round(s['end']*fps); todo=[(n,out/f'{n:05d}.png') for n in range(f0,f1) if n%step==0]
    if stills: n=int(f0+(f1-f0)*.72)//step*step; todo=[(n,out/f"{s['id']:02d}.png")]
    todo=[(n,p) for n,p in todo if not (p.exists() and p.stat().st_size>1000)]; t9=time.time()
    for n,path in todo:
        t=n/fps-s['start']; q=clamp(t/max(.01,s['end']-s['start'])); q=ease(q) if s['cam_move'] in ('left','right','pull') else q; c=[a+(b-a)*q for a,b in zip(s['a'],s['b'])]
        cam.location=c[:3]; d=Vector(c[3:6])-cam.location; cam.rotation_euler=d.to_track_quat('-Z','Y').to_euler(); cd.lens=c[6]; cd.dof.focus_distance=d.length
        for f in an: f(t,s)
        for a,o,sh in s.get('cards',[]):
            im=bpy.data.images[o['img']]; im.filepath=os.path.join(folder,a['img']%n); im.reload(); x=a['x']+((1.4 if a['x']>=0 else -1.4)*(1-ease(t/.75)) if a['move']=='walk_in' else 0); o.location.x=x; sh.location.x=x
        for o in faces: o.rotation_euler=(0,0,math.atan2(cam.location.x-o.location.x,-(cam.location.y-o.location.y))*.8)
        tmp=out/'part.png'; r.filepath=str(tmp); bpy.ops.render.render(write_still=True); os.replace(tmp,path)
    print('SHOT',s['id'],s['place'],len(todo),'pictures',round(time.time()-t9,1),'s',flush=True)
if __name__=='__main__':
    from pathlib import Path
    a=sys.argv[sys.argv.index('--')+1:]; plan=json.loads(Path(a[0]).read_text(encoding='utf-8')); out=Path(a[1]); out.mkdir(parents=True,exist_ok=True)
    for s in plan['shots']: film(s,plan,str(Path(a[0]).parent),out,len(a)>2)
