import type { Poster } from './Workshop';

export const series = { classic: '经典插画', journal: '手帐批注', editorial: '大字杂志', ink: '水墨书卷' };
const colors = {
  blue: ['#102b50', '#2856c4', '#ffda45', '#edf4ff'],
  green: ['#103c35', '#147160', '#d6ed69', '#edf6ed'],
  peach: ['#53221e', '#be4127', '#ffc663', '#fff0e4'],
};

export function paintSeries(c: CanvasRenderingContext2D, p: Poster, logo: boolean,
                            names: string[], main: boolean, masthead?: string) {
  const [ink, accent, pop, tint] = colors[p.theme];
  const journal = p.style === 'journal', brush = p.style === 'ink', bold = p.style === 'editorial';
  const cover = main && !p.catalog;
  const paper = journal ? '#fffaf0' : brush ? '#f8f5e9' : tint;
  const face = brush ? '"Songti SC", STSong, serif' : '"PingFang SC", "Microsoft YaHei", "Hiragino Sans GB", sans-serif';
  function rect(x:number,y:number,w:number,h:number,color:string) {
    c.fillStyle=color; c.fillRect(x,y,w,h);
  }
  function disc(x:number,y:number,r:number,color:string) {
    c.beginPath(); c.arc(x,y,r,0,Math.PI*2); c.fillStyle=color; c.fill();
  }
  function label(s:string,x:number,y:number,sz:number,color=ink,max=922,weight=700) {
    c.font=`${weight} ${sz}px ${face}`; c.fillStyle=color;
    c.fillText(s,x,y,max);
  }
  function lines(s:string,top:number,size:number,width:number,count:number,x:number,color:string) {
    if (masthead && s.includes('\n')) {
      // Respect deliberate headline breaks in daily covers, even at large type sizes.
      count = Math.min(count, s.split('\n').length);
    }
    let rows:string[]=[];
    for (;size>=24;size-=2) {
      c.font=`800 ${size}px ${face}`;
      rows=[''];
      for (const ch of s.trim()) {
        if (ch==='\n' || c.measureText(rows[rows.length-1]+ch).width>width) rows.push('');
        if (ch!=='\n') rows[rows.length-1]+=ch;
      }
      if (rows.length<=count && (rows.length===1 || rows.at(-1)!.length>1 || s.includes('\n'))) break;
    }
    if (rows.length>count) throw Error('文字过长，请缩短标题或副标题。');
    rows.forEach((v,i)=>label(v,x,top+size*(1+i*1.2),size,color,width,800));
    return top+rows.length*size*1.2;
  }
  c.textAlign='left';
  rect(0,0,1080,1440, paper);
  if (journal) {
    for(let i=0;i<1440;i+=44) {rect(0,i,1080,1,'#d6e1db');rect(i,0,1,1440,'#d6e1db');}
    rect(46,0,2,1440,'#ebab9c');
  } else if (brush) {
    disc(894,cover?880:76,cover?102:32,'#cf533e');
    for(let j=0;j<5;j++) {
      c.beginPath();c.moveTo(0,1440);
      for(let x=0;x<=1080;x+=3) {
        const h= Math.sin(x/151+j*1.7)*86+Math.cos(x/58+j)*22+Math.sin(x*1.3)*4;
        c.lineTo(x,(cover?984:1318)+j*(cover?77:26)+h*(cover?1:0.38));
      }
      c.lineTo(1080,1440);c.closePath();c.fillStyle=ink+'39';c.fill();
    }
  } else if (bold) {
    rect(0,0,1080,cover?1440:22,accent);
    if (cover) {
      for(let i=0;i<7;i++) {
        c.beginPath(); c.arc(996,1342,135+i*63,Math.PI,Math.PI*1.5);
        c.lineWidth=32; c.strokeStyle=pop; c.stroke();
      }
    }
  }
  const fg=bold&&cover?'#ffffff':ink;
  label(masthead ?? (logo?'拾 光 教 研':'电 子 资 料'),82,99,30,fg);
  if (cover && p.badge) {
    rect(688,53,306,66,journal||bold?pop:ink);
    label(p.badge,710,99,34,journal||bold?ink:paper,262);
  }
  rect(82,139,916,3,fg);
  if (cover) {
    if (journal) {
      c.save();c.translate(536,649);c.rotate(-0.036);
      c.shadowColor='#11224422';c.shadowBlur=28;c.shadowOffsetY=15;
      rect(-460,-363,920,726,'#ffffff');c.shadowColor='transparent';
      rect(-148,-394,296,75,pop+'da');rect(-395,106,665,43,pop);
      lines(p.title,-247,masthead ? 110 : 123,800,3,-396,ink);
      lines(p.subtitle,180,45,802,2,-396,accent);
      c.restore();
      c.strokeStyle=accent;c.lineWidth=9;c.lineCap='round';c.beginPath();
      c.moveTo(745,1160);c.lineTo(801,1214);c.quadraticCurveTo(878,1095,969,1050);c.stroke();
      for(let i=0;i<3;i++) rect(90,1158+i*55,440-i*80,5,accent+'60');
    } else if (bold) {
      rect(84,233,129,29,pop);
      const end=lines(p.title,302,149,918,3,73,fg);
      rect(78,end+44,924,152,pop);
      lines(p.subtitle,end+63,48,870,2,103,ink);
    } else {
      const end=lines(p.title,264,118,905,3,85,ink);
      rect(90,end+32,96,7,'#b94832');
      lines(p.subtitle,end+68,43,860,2,88,accent);
    }
    return 0;
  }
  const end=lines(p.title,173,78,910,2,80,ink);
  const bottom=p.subtitle.trim()?lines(p.subtitle,end+15,36,916,2,82,accent):end;
  if (!p.catalog) {
    rect(84,bottom+27,164,10,journal?pop:accent);
    label('内 页 预 览',82,1380,28,ink);
    return bottom+65;
  }
  const top=bottom+52;
  const cols=names.length>18?2:1;
  const rows=Math.ceil(Math.min(names.length,40)/cols);
  const height=Math.min(115,(1308-top)/Math.max(rows,1));
  const width=920/cols;
  names.slice(0,40).forEach((name,i)=>{
    const x=80+Math.floor(i/rows)*width,y=top+i%rows*height;
    const size=Math.min(cols===2?27:38,Math.floor(height*.56));
    const pad=cols===2?52:86;
    rect(x,y,width-10,height-4,i%2?'#ffffffc0':tint);
    rect(x,y,pad-6,height-4,journal?pop:accent);
    label(String(i+1).padStart(2,'0'),x+8,y+height*.62,size*.88,journal?ink:'#ffffff',pad-19);
    const limit=width-pad-35;
    const actual=Math.min(size,Math.max(23,Math.floor(limit/Math.max(1,Array.from(name).length))));
    c.font=`600 ${actual}px ${face}`;
    let title=name;
    if(c.measureText(title).width>limit){
      const chars=Array.from(name);
      while(chars.length && c.measureText(chars.join('')+'…').width>limit) chars.pop();
      title=chars.join('')+'…';
    }
    label(title,x+pad+8,y+height*.48+actual*.35,actual,ink,limit,600);
  });
  label(`共 ${names.length} 份资料`+(names.length>40?'  ·  展示前 40 份':''),82,1380,33,ink);
  return 0;
}
