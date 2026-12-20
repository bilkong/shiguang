export type Lesson = {topic:string; focus:string; date:string};
export type Course = {title:string; subject:string; grade:string; minutes:number; goal:string; org:string; teacher:string; contact:string; logo:string; qr:string; theme:number; layout:string; lessons:Lesson[]};
export const themes = [
  ['青竹书卷','#16473e','#317d68','#f5f4e8','#df855b'],
  ['晴空蓝','#163660','#2769bd','#eff6ff','#ffae50'],
  ['杏子手帐','#663825','#bd593c','#fff2e1','#efa83b'],
  ['丁香紫','#362c66','#7553b3','#f4efff','#e888a6'],
  ['森林绿','#103f41','#008471','#e7f8ef','#f5b04c'],
  ['深蓝金','#162844','#3c5073','#faf5eb','#c39347'],
];
export const layouts=['规划长图','招生海报','上课时间表'];
export const emptyLesson=():Lesson=>({topic:'',focus:'',date:''});
export const fresh=():Course=>({title:'',subject:'语文',grade:'',minutes:90,goal:'',org:'',teacher:'',contact:'',logo:'',qr:'',theme:0,layout:layouts[0],lessons:[]});
export function image(src:string):Promise<HTMLImageElement | null>{
  if(!src)return Promise.resolve(null);
  const i=new Image(); i.src=src; return i.decode().then(()=>i);
}
export function drawPoster(canvas:HTMLCanvasElement,p:Course,offset:number,logo:HTMLImageElement|null,qr:HTMLImageElement|null){
  const c=canvas.getContext('2d')!;
  const [,ink,accent,paper,sun]=themes[p.theme];
  const schedule=p.layout===layouts[2], brief=p.layout===layouts[1];
  const font=(size:number,bold=false)=>`${bold?'bold':'normal'} ${size}px "PingFang SC","Hiragino Sans GB","Microsoft YaHei",sans-serif`;
  function wrap(text:string,size:number,width:number,bold=false){
    c.font=font(size,bold); const lines:string[]=[]; let line='';
    for(const char of Array.from(text)){
      if(char==='\n'||(line&&c.measureText(line+char).width>width)){lines.push(line);line='';}
      if(char!=='\n')line+=char;
    }
    if(line)lines.push(line);
    for(let i=1;i<lines.length;i++){
      const last=Array.from(lines[i-1]), next=Array.from(lines[i]);
      if(next.length<5 && last.length>10){
        const mid=Math.ceil((last.length+next.length)/2);
        const comma=last.findIndex((x,j)=>j>=mid-6 && j<=mid+5 && /[，；、]/.test(x));
        const split=comma<0?mid:comma+1;
        const rest=last.splice(split);
        if(/^[，。、！？；：”）》]/.test(rest[0]))last.push(rest.shift()!);
        lines[i-1]=last.join('');lines[i]=rest.concat(next).join('');
      }
    }
    return lines;
  }
  const title=wrap(p.title||'课程名称',67,910,true);
  const meta=wrap([p.grade,p.subject,`${p.lessons.length} 次课`,`每次 ${p.minutes} 分钟`].filter(Boolean).join('   /   '),32,920);
  const top=191+title.length*85+meta.length*47;
  const rows=p.lessons.slice(offset,offset+10).map(l=>{
    const h=wrap(l.topic||'待填写课题',39,772,true);
    const desc=wrap(schedule?l.date:brief?'':l.focus,32,772);
    return {h,desc,height:54+h.length*54+desc.length*46};
  });
  const footer=wrap([p.teacher&&`授课老师  ${p.teacher}`,p.contact].filter(Boolean).join('\n'),31,qr?690:910);
  const footerH=Math.max(qr?224:0,footer.length*46+16);
  const body=rows.reduce((n,r)=>n+r.height,0);
  canvas.width=1080;canvas.height=Math.max(1350,top+body+footerH+130);
  const extra=Math.min(210,(canvas.height-top-body-footerH-130)/Math.max(1,rows.length));
  function box(x:number,y:number,w:number,h:number,r:number,color:string){c.fillStyle=color;c.beginPath();c.roundRect(x,y,w,h,r);c.fill();}
  function text(t:string,x:number,y:number,size:number,color:string,bold=false,max=960){c.font=font(size,bold);c.fillStyle=color;c.fillText(t,x,y,max);}
  function photo(i:HTMLImageElement,x:number,y:number,s:number){const k=s/Math.max(i.width,i.height);c.drawImage(i,x+(s-i.width*k)/2,y+(s-i.height*k)/2,i.width*k,i.height*k);}
  box(0,0,1080,canvas.height,0,paper);
  box(0,0,1080,top+28,0,ink);
  c.save(); c.globalAlpha=.16;
  for(let i=0;i<6;i++){c.beginPath();c.arc(955,56,100+i*27,0,2*Math.PI);c.lineWidth=2;c.strokeStyle='white';c.stroke();}
  c.restore();box(918,48,68,68,34,sun);
  if(logo){box(72,37,80,80,12,'white');photo(logo,76,41,72);}
  const tag=schedule?'上课时间表':brief?'课程介绍':'课程规划';
  text([p.org,tag].filter(Boolean).join('   /   '),logo?172:76,89,32,'white',true,704);
  title.forEach((l,i)=>text(l,73,202+i*85,67,'white',true));
  meta.forEach((l,i)=>text(l,77,183+title.length*85+i*47,32,'#f3f6fd'));
  let y=top+16;
  box(46,y,988,body+rows.length*extra+22,26,'white');
  rows.forEach(({h,desc,height},i)=>{
    if(i)box(85,y,910,2,1,paper);
    const base=y+extra/2+30;
    box(83,base,80,64,p.theme===2?8:28,accent);
    text(String(offset+i+1).padStart(2,'0'),101,base+44,34,'white',true,48);
    h.forEach((l,k)=>text(l,193,base+46+k*54,39,ink,true));
    desc.forEach((l,k)=>text(l,193,base+42+h.length*54+k*46,32,'#475769'));
    y+=height+extra;
  });
  y+=56;
  footer.forEach((l,i)=>text(l,75,y+44+i*46,31,ink));
  if(qr){box(800,y,208,208,8,'white');photo(qr,812,y+12,184);}
  if(p.lessons.length>10)text(`${offset/10+1}  /  ${Math.ceil(p.lessons.length/10)}`,75,canvas.height-29,26,accent,true);
}
