import type { Poster } from './Workshop';

export const illustrated = { editorial: '奶油拼贴', meadow: '晴空原野', folio: '极简书系' };
export type Illustration = keyof typeof illustrated;
type Ctx = CanvasRenderingContext2D;
export function illustratedStyle(s?: string): s is Illustration {
  return s === 'editorial' || s === 'meadow' || s === 'folio';
}

export function palette(style: Illustration, theme: Poster['theme']) {
  const [ink, accent, light, deep] = {
    blue: ['#162e4a', '#285db3', '#b6def9', '#30598f'],
    green: ['#143e35', '#18745c', '#bfe6da', '#276851'],
    peach: ['#522e28', '#c3452e', '#ffdac6', '#b35440'],
  }[theme];
  if (style === 'editorial') return { ink:'#342b28', accent, paper:'#fff2d6', panel:'#fffdf6', light, deep };
  if (style === 'folio') return { ink:'#252520', accent:theme === 'blue' ? '#264687' : accent, paper:'#f6f3e9', panel:'#ebe6d9', light, deep };
  return { ink, accent, paper:light, panel:'#fffef4', light, deep };
}

// Deterministic paper grain keeps downloaded graphics and previews consistent.
function grain(c: Ctx) {
  let seed = 1337;
  const rand = () => (seed = Math.imul(seed, 16807) >>> 0) / 4294967296;
  c.fillStyle = '#592c1310';
  for (let i=0; i<16500; i++) c.fillRect(rand()*1080, rand()*1440, 1+rand()*3, 1.6);
}

export function backdrop(c: Ctx, style: Illustration, theme: Poster['theme'], cover: boolean) {
  const {paper, accent, ink, light, deep} = palette(style, theme);
  c.save();
  function path(d:string, color:string, stroke=0) {
    const shape = new Path2D(d);
    if (stroke) { c.strokeStyle=color; c.lineWidth=stroke; c.stroke(shape); }
    else { c.fillStyle=color; c.fill(shape); }
  }
  function dot(x:number, y:number, r:number, color:string) {
    c.fillStyle=color; c.beginPath(); c.arc(x,y,r,0,Math.PI*2); c.fill();
  }
  function flower(x:number,y:number,r:number,color:string) {
    for(let i=0;i<8;i++) dot(x+Math.cos(i*Math.PI/4)*r,y+Math.sin(i*Math.PI/4)*r,r*.58,color);
    dot(x,y,r*.62,'#ffb62e');
  }
  c.fillStyle=paper; c.fillRect(0,0,1080,1440);
  c.lineCap='round'; c.lineJoin='round';
  if(style==='editorial') {
    const y = cover ? 1050 : 1360;
    c.save(); c.translate(0,y);
    const edge='M0 38 L135 12 178 17 322 -18 357 -10 530 -42 576 -34 800 -73 865 -69 1080 -114 V440 H0Z';
    path(edge,accent);
    c.save(); c.clip(new Path2D(edge));
    for(let i=0;i<29;i++) {
      path(`M${i*46-120} 425 l100 -540 M0 ${i*44-65} l1080 -128`, '#ffffff20', 3);
    }
    c.restore();
    if(cover) {
      // Cut-out book with stacked leaves, bookmark and a sharpened pencil.
      c.translate(490,128);c.rotate(-.12);
      c.shadowColor='#321b1433';c.shadowBlur=16;c.shadowOffsetY=14;
      const book='M-303 -143 Q-121 -180 0 -79 Q122 -180 303 -143 L330 153 Q155 123 0 200 Q-141 128 -330 153Z';
      path(book,'#fffdf5',28);path(book,'#ff7852');
      c.shadowColor='transparent';
      path('M-281 -163 Q-104 -180 0 -95 Q125 -190 276 -158 L298 116 Q117 93 0 175 Q-125 94 -300 116Z','#ebd3ac');
      path('M-259 -182 Q-102 -182 0 -95 L0 169 Q-116 68 -287 94Z','#fff8e6');
      path('M0 -95 Q130 -199 261 -187 L286 94 Q117 78 0 169Z','#fffefa');
      for(let i=0;i<5;i++) {
        const h=-117+i*36;
        path(`M-219 ${h} q104 5 171 54 M49 ${h+50} q61 -47 164 -55`,'#d4c6b3',6);
      }
      path('M-176 -170 L-115 -153 -121 -24 -149 -53 -187 -36Z','#f05a3c');
      c.translate(278,-132); c.rotate(.66);
      path('M-35 -228 H35 V131 L0 219 -35 131Z','#fff9ec',21);
      path('M-35 -221 H35 V131 L0 219 -35 131Z','#ffce86');
      path('M-35 -177 H35 V132 H-35Z','#ffae1c');path('M-11 -177 H12 V132 H-11Z','#ffe477');
      path('M-35 -228 H35 V-182 H-35Z','#ff7852');path('M-35 -191 H35 V-166 H-35Z',ink);path('M-15 182 H15 L0 219Z',ink);
    }
    c.restore();
    if(cover) {
      flower(154,931,53,'#f66e47');flower(921,1270,42,'#fff8e7');
      path('M916 854 Q923 930 976 944 Q918 948 910 1022 Q904 952 846 944 Q904 926 916 854Z','#ffbe22');
      path('M74 157 Q306 134 455 147 M190 170 Q365 143 487 154','#f9794c',9);
    } else flower(940,1344,32,'#ff734c');
  } else if(style==='meadow') {
    const sky=c.createLinearGradient(0,0,0,1300); sky.addColorStop(0,light);sky.addColorStop(.86,'#fffbe4');
    c.fillStyle=sky;c.fillRect(0,0,1080,1440);
    if(!cover) {c.translate(0,1010);c.scale(1,.30);}
    dot(840,1016,137,'#ffca52');
    path('M0 797 Q85 742 150 791 Q238 798 257 841 H0Z M1080 711 Q966 704 946 778 Q846 770 803 813 H1080Z','#ffffffbd');
    path('M0 1121 Q236 916 549 1067 T1080 988 V1440 H0Z','#8dc7ba');
    path('M0 1090 Q277 1114 593 1226 L1080 1114 V1440 H0Z','#bfda79');
    path('M0 1328 Q586 1289 1080 1040 V1440 H0Z','#589969');
    path('M0 1247 Q497 1235 1080 1430 V1440 H0Z',theme==='peach'?'#326453':deep);
    if(cover) {
      for(let i=0;i<35;i++) {
        const x=(i*227)%1080, y=1325+(i*83)%120;
        path(`M${x} ${y+62} l-7 -62`,'#d5df88',3); flower(x-7,y,4+i%6,'#fffcee');
      }
      c.setLineDash([15,18]);path('M-20 990 C364 1130 411 837 251 887 S349 1173 619 926',ink,4);c.setLineDash([]);
      path('M489 877 L780 786 645 978 601 920Z','#ffffff');
      path('M600 918 L780 786 622 937 589 984Z','#7799b5');path('M589 984 L622 937 645 978Z','#acc5d8');
    }
  } else {
    c.fillStyle=accent; c.fillRect(0,0,25,1440);
    if(cover) {
      c.beginPath();c.arc(551,1145,247,0,Math.PI*2);c.clip();
      dot(551,1145,247,'#e1dccb'); dot(609,1047,98,'#ee623c');
      path('M302 1167 Q450 1039 608 1151 T860 1100 V1430 H280Z',accent);
      for(let i=0;i<19;i++) path(`M260 ${1102+i*16} q127 130 318 55 t275 -7`,paper,4);
    } else {dot(915,1354,31,accent);dot(965,1354,31,'#ee623c');}
  }
  c.restore();grain(c);
}
