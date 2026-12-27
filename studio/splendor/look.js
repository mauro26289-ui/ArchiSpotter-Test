/* Realistic look for the pictures (not used for the AR model): stone, brick, sand and paving drawn in the shader
   from the world position (the model has no texture coordinates), a physical sky with an afternoon sun,
   image-based light from that sky and ambient occlusion. */
import * as THREE from 'three';
import {Sky} from 'three/addons/objects/Sky.js';
import {EffectComposer} from 'three/addons/postprocessing/EffectComposer.js';
import {RenderPass} from 'three/addons/postprocessing/RenderPass.js';
import {GTAOPass} from 'three/addons/postprocessing/GTAOPass.js';
import {OutputPass} from 'three/addons/postprocessing/OutputPass.js';

const KIND = {stone: 1, stone2: 1, brick: 2, sand: 3, ground: 4, paving: 5, marble: 6, wood: 7, road: 8, pit: 9, leaf: 10, bronze: 11, rock: 12, plateau: 14, pmarble: 13, gold: 11,
  pfloor: 15, coffer: 16, domeskin: 17, granite: 18, granite2: 18, porphyry: 18, stucco: 16, giallo: 6, tile: 19, rubble: 9, basalt: 5, tuff: 1};

const NOISE = /* glsl */`
float hash31(vec3 p){p=fract(p*0.3183099+0.1);p*=17.0;return fract(p.x*p.y*p.z*(p.x+p.y+p.z));}
float vnoise(vec3 x){vec3 i=floor(x),f=fract(x);f=f*f*(3.0-2.0*f);
  return mix(mix(mix(hash31(i),hash31(i+vec3(1,0,0)),f.x),mix(hash31(i+vec3(0,1,0)),hash31(i+vec3(1,1,0)),f.x),f.y),
             mix(mix(hash31(i+vec3(0,0,1)),hash31(i+vec3(1,0,1)),f.x),mix(hash31(i+vec3(0,1,1)),hash31(i+vec3(1,1,1)),f.x),f.y),f.z);}
float fbm(vec3 p){float a=0.5,s=0.0;for(int i=0;i<5;i++){s+=a*vnoise(p);p*=2.03;a*=0.5;}return s;}
float line(float v,float w){float f=fract(v);return smoothstep(0.0,w,f)*smoothstep(0.0,w,1.0-f);}
`;

/* Pattern factor (multiplies the base colour) for each kind of surface. */
const PATTERN = /* glsl */`
vec3 pattern(vec3 p, vec3 n){
  float horiz=step(0.7,abs(n.y));
  float s=atan(p.z/78.0,p.x/94.5)*86.0;            // distance along the ellipse, for the curved walls
  float along=mix(s,p.x+p.z*0.37,step(110.0,length(p.xz))); // straight buildings outside the ring
  along=mix(along,mix(p.x,p.z,step(abs(n.z),abs(n.x))),uStraight);   // no ring: walls run along x or z
  vec3 c=vec3(1.0);
  float mottle=fbm(p*0.45), fine=fbm(p*5.0);
  if(uKind==1){                                   // travertine blocks
    float course=floor(p.y/0.78);
    float bx=mix(along,p.x,horiz), by=mix(p.y,p.z,horiz);
    float joints=line(by/0.78,0.035)*line((bx+course*0.61)/1.7,0.02);
    float block=hash31(vec3(floor((bx+course*0.61)/1.7),course,7.0));
    c=vec3(0.86+0.18*block)*(0.82+0.32*mottle)*(0.9+0.15*fine);
    c*=mix(0.62,1.0,joints);
    // travertine pores
    c*=1.0-0.18*smoothstep(0.72,0.8,vnoise(p*vec3(9.0,22.0,9.0)));
    float streak=fbm(vec3(along*0.9,p.y*0.06,3.0));
    c*=mix(1.0,mix(0.55,1.0,smoothstep(0.25,0.7,streak)),uWear);           // rain streaks
    c*=mix(1.0,0.7+0.3*smoothstep(0.0,4.0,p.y),uWear);                       // dirt near the ground
    c=mix(c,c*vec3(0.92,0.95,0.86),uWear*smoothstep(0.5,0.8,fbm(p*0.2)));     // lichen
  } else if(uKind==2){                            // Roman brick: thin courses, thick mortar
    float bx=mix(along,p.x,horiz), by=mix(p.y,p.z,horiz);
    float course=floor(by/0.075);
    float id=hash31(vec3(floor((bx+course*0.2)/0.42),course,3.0));
    float mortar=line(by/0.075,0.2)*line((bx+course*0.2)/0.42,0.04);
    vec3 brick=vec3(1.0,0.96,0.92)*(0.8+0.36*id);
    c=mix(vec3(1.22,1.2,1.12),brick,mortar)*(0.8+0.35*mottle);
    c*=mix(1.0,0.75+0.25*smoothstep(0.2,0.7,fbm(vec3(along*0.5,p.y*0.08,1.0))),uWear);
  } else if(uKind==3){                            // sand of the arena, raked
    c=vec3(0.92+0.16*fine)*(0.9+0.15*mottle)*(0.96+0.04*sin(p.x*3.0+fbm(p*0.3)*6.0));
  } else if(uKind==4){                            // grass and bare earth
    float g=smoothstep(0.35,0.65,fbm(p*0.05));
    c=mix(vec3(1.15,1.02,0.84),vec3(0.8,0.97,0.72),g)*(0.82+0.28*fine);
  } else if(uKind==5){                            // paving slabs
    float j=line(p.x/1.4,0.03)*line((p.z+floor(p.x/1.4)*0.5)/1.4,0.03);
    c=vec3(0.9+0.15*hash31(floor(vec3(p.x/1.4,0.0,(p.z+floor(p.x/1.4)*0.5)/1.4))))*mix(0.72,1.0,j)*(0.88+0.2*mottle);
    c*=mix(1.0,0.85+0.15*fine,uWear);
  } else if(uKind==6){                            // marble with faint veins
    float v=abs(sin((p.x+p.y*0.7+fbm(p*0.8)*5.0)*2.0));
    c=vec3(0.95+0.05*fine)*mix(0.9,1.0,smoothstep(0.0,0.15,v))*mix(1.0,0.7+0.3*mottle,uWear);
  } else if(uKind==7){                            // wood
    c=vec3(0.85+0.2*vnoise(vec3(along*0.3,p.y*12.0,p.z*12.0)))*(0.9+0.15*fine);
  } else if(uKind==8){                            // asphalt with worn lanes
    c=vec3(0.85+0.25*fine)*(0.9+0.2*mottle);
  } else if(uKind==9){                            // rubble and earth
    c=vec3(0.75+0.35*fine)*(0.75+0.4*mottle);
  } else if(uKind==10){                           // leaves
    c=vec3(0.75+0.45*fine);
  } else if(uKind==11){                           // bronze with patina
    c=mix(vec3(1.0),vec3(0.55,0.95,0.8),uWear*smoothstep(0.4,0.7,mottle));
  } else if(uKind==12){                           // limestone of the Acropolis rock: strata and cracks
    float strata=fbm(vec3(p.x*0.02,p.y*0.35,p.z*0.02));
    c=vec3(0.78+0.3*strata)*(0.8+0.3*fbm(p*0.12))*(0.88+0.2*fine);
    c*=mix(0.7,1.0,smoothstep(0.08,0.18,abs(fbm(p*0.06)-0.5)));
    c=mix(c,c*vec3(0.85,0.9,0.7),smoothstep(0.55,0.75,fbm(p*0.03+3.0))*step(0.3,n.y));
  } else if(uKind==14){                           // top of the rock: bare limestone, worn smooth, dust in the hollows
    c=vec3(0.92+0.14*fbm(p*0.08))*(0.9+0.14*fine);
    c=mix(c,c*vec3(1.05,0.97,0.86),smoothstep(0.45,0.7,fbm(p*0.03+7.0)));
    c*=mix(0.93,1.0,smoothstep(0.02,0.06,abs(fbm(p*0.15)-0.5)));
  } else if(uKind==13){                           // Pentelic marble blocks: thin joints, warm patina when old
    float along=mix(p.x+p.z,p.x,horiz), by=mix(p.y,p.z,horiz);
    float course=floor(by/0.9);
    float joints=line(by/0.9,0.02)*line((along+course*0.7)/1.6,0.012);
    float block=hash31(vec3(floor((along+course*0.7)/1.6),course,5.0));
    c=vec3(0.95+0.08*block)*(0.92+0.1*mottle)*mix(0.8,1.0,joints);
    vec3 patina=mix(vec3(1.0),vec3(1.02,0.9,0.72),smoothstep(0.3,0.7,fbm(p*0.35+1.0)));
    c*=mix(vec3(1.0),patina*(0.8+0.25*fine),uWear);
    c*=mix(1.0,0.72+0.28*smoothstep(0.0,3.0,p.y),uWear);
  } else if(uKind==15){                           // Pantheon floor: squares and circles of porphyry, granite and giallo antico
    vec2 q=p.xz/2.45, cell=floor(q), f=fract(q)-0.5;
    float checker=mod(cell.x+cell.y,2.0), alt=mod(cell.x,2.0);
    vec3 giallo=vec3(0.95,0.84,0.62), porph=vec3(0.66,0.36,0.33), gran=vec3(0.66,0.65,0.63), pav=vec3(1.0,0.97,0.94);
    float inner=checker>0.5?step(length(f),0.34):step(max(abs(f.x),abs(f.y)),0.3);
    vec3 mid=checker>0.5?mix(porph,gran,alt):mix(pav,porph,alt);
    c=mix(checker>0.5?pav:giallo,mid,inner);
    c*=mix(0.78,1.0,line(q.x,0.012)*line(q.y,0.012))*(0.92+0.12*fine);
    c*=mix(1.0,0.88+0.12*mottle,uWear);
  } else if(uKind==16){                           // concrete and stucco: fine grain, stains when old
    c=vec3(0.94+0.08*fine)*(0.92+0.12*mottle);
    c*=mix(1.0,0.78+0.22*smoothstep(0.3,0.75,fbm(p*0.12+4.0)),uWear);
  } else if(uKind==17){                           // dome sheets (lead today, gilded bronze tiles then): seams
    float ang=atan(p.z,p.x)*length(p.xz);
    c=vec3(0.9+0.14*fine)*mix(0.72,1.0,line(ang/1.4,0.03)*line(p.y/1.8,0.03));
    c*=mix(1.0,0.82+0.25*mottle,uWear);
  } else if(uKind==18){                           // granite and porphyry: speckled, polished
    float sp=hash31(floor(p*28.0));
    c=vec3(0.82+0.32*sp)*(0.94+0.1*mottle);
    c*=mix(1.0,0.85+0.15*fbm(vec3(p.x,p.y*0.2,p.z)*0.8),uWear);
  } else if(uKind==19){                           // roof tiles: rows of cover tiles running down the slope
    vec2 h=n.xz; float across=length(h)>0.05?dot(p.xz,normalize(vec2(-h.y,h.x))):p.x;
    float down=length(h)>0.05?dot(p.xz,normalize(h)):p.z;
    float ridge=0.5+0.5*cos(across*6.2832/0.42);
    c=vec3(0.78+0.3*ridge)*(0.9+0.14*hash31(floor(vec3(across/0.42,down/0.5,1.0))))*(0.88+0.2*mottle);
    c*=mix(0.8,1.0,line(down/0.5,0.08));
  }
  return c;
}`;

export function texturize(group, wear, straight = false) {
  group.traverse(o => {
    if (!o.isMesh) return;
    const kind = KIND[o.material.name] || KIND[o.name.replace(/^p\d$/, '')] || 0;
    if (!kind) return;
    const m = o.material;
    m.onBeforeCompile = shader => {
      shader.uniforms.uKind = {value: kind};
      shader.uniforms.uWear = {value: wear};
      shader.uniforms.uStraight = {value: straight ? 1 : 0};
      shader.vertexShader = shader.vertexShader
        .replace('#include <common>', '#include <common>\nvarying vec3 vWPos;\nvarying vec3 vWNor;')
        .replace('#include <begin_vertex>', '#include <begin_vertex>\nvWPos=(modelMatrix*vec4(transformed,1.0)).xyz;\nvWNor=normalize(mat3(modelMatrix)*objectNormal);');
      shader.fragmentShader = shader.fragmentShader
        .replace('#include <common>', '#include <common>\nvarying vec3 vWPos;\nvarying vec3 vWNor;\nuniform int uKind;\nuniform float uWear;\nuniform float uStraight;\n' + NOISE + PATTERN)
        .replace('#include <color_fragment>', '#include <color_fragment>\ndiffuseColor.rgb*=pattern(vWPos,normalize(vWNor));');
    };
    m.customProgramCacheKey = () => 'k' + kind + '-' + wear + (straight ? 's' : '');
    m.side = THREE.DoubleSide;
  });
}

export function sceneLook(scene, renderer, {elevation = 44, azimuth = 320, noenv = false, nosky = false, shadow = 260, env = 0.55, fogNear = 420, fogFar = 1500, far = 1200} = {}) {
  const sky = new Sky(); sky.scale.setScalar(20000);
  const u = sky.material.uniforms;
  u.turbidity.value = 3; u.rayleigh.value = 2.2; u.mieCoefficient.value = 0.004; u.mieDirectionalG.value = 0.82;
  const sun = new THREE.Vector3().setFromSphericalCoords(1, THREE.MathUtils.degToRad(90 - elevation), THREE.MathUtils.degToRad(azimuth));
  u.sunPosition.value.copy(sun);
  if (!noenv) {
  // light from the sky: an equirectangular gradient with a warm glow where the sun is (PMREM of the Sky
  // object itself comes out black in software WebGL)
  const pmrem = new THREE.PMREMGenerator(renderer);
  const cv = document.createElement('canvas'); cv.width = 512; cv.height = 256; const cx = cv.getContext('2d');
  const gr = cx.createLinearGradient(0, 0, 0, 256);
  gr.addColorStop(0, '#3f72b4'); gr.addColorStop(0.3, '#6f9bcf'); gr.addColorStop(0.42, '#94b6da'); gr.addColorStop(0.48, '#c4d6e6'); gr.addColorStop(0.5, '#e6e0d2'); gr.addColorStop(0.53, '#8a7a62'); gr.addColorStop(1, '#5c5042');
  cx.fillStyle = gr; cx.fillRect(0, 0, 512, 256);
  const sx = (azimuth / 360) * 512, sy = (0.5 - elevation / 180) * 256;
  for (const shift of [-512, 0, 512]) {   // drawn three times so the glow wraps around the seam
    const glow = cx.createRadialGradient(sx + shift, sy, 0, sx + shift, sy, 90);
    glow.addColorStop(0, 'rgba(255,236,200,0.95)'); glow.addColorStop(1, 'rgba(255,236,200,0)'); cx.fillStyle = glow; cx.fillRect(0, 0, 512, 256);
  }
  const tex = new THREE.CanvasTexture(cv); tex.mapping = THREE.EquirectangularReflectionMapping; tex.colorSpace = THREE.SRGBColorSpace;
  scene.environment = pmrem.fromEquirectangular(tex).texture;
  if (!nosky) scene.background = tex;
  scene.backgroundIntensity = 1.0;
  scene.environmentIntensity = env;
  }
  scene.fog = new THREE.Fog(0xd9dcd8, fogNear, fogFar);
  const light = new THREE.DirectionalLight(0xffe2bd, 3.4);
  light.position.copy(sun).multiplyScalar(far / 3);
  light.castShadow = true;
  Object.assign(light.shadow.camera, {left: -shadow, right: shadow, top: shadow, bottom: -shadow, near: 10, far: far});
  light.shadow.mapSize.set(4096, 4096); light.shadow.bias = -0.0003; light.shadow.normalBias = 0.5;
  scene.add(light);
  scene.add(new THREE.HemisphereLight(0xcfdcec, 0x7a6650, 0.35));
}

export function draw(renderer, scene, camera, w, h) {
  const composer = new EffectComposer(renderer);
  composer.setSize(w, h);
  composer.addPass(new RenderPass(scene, camera));
  const ao = new GTAOPass(scene, camera, w, h);
  ao.updateGtaoMaterial({radius: 2.2, distanceExponent: 1.4, thickness: 2.5, scale: 1.0, samples: 16});
  ao.blendIntensity = 0.9;
  composer.addPass(ao);
  composer.addPass(new OutputPass());
  composer.render();
}
