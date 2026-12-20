import {useEffect,useRef,useState} from 'react';
import {Link} from 'react-router-dom';
import {ArrowDown,ArrowUp,Download,Plus,Sparkles,Trash2} from 'lucide-react';
import {api} from './data';
import {drawPoster,emptyLesson,fresh,image,layouts,themes,type Course,type Lesson} from './coursePoster';

function download(blob:Blob,name:string){
  const url=URL.createObjectURL(blob),a=document.createElement('a');
  a.href=url;a.download=name.replace(/[\\/:*?"<>|]/g,'-');a.click();setTimeout(()=>URL.revokeObjectURL(url),30000);
}
function Poster({course,offset,valid}:{course:Course;offset:number;valid:boolean}){
  const canvas=useRef<HTMLCanvasElement>(null);
  const [error,fail]=useState(''),[ready,set]=useState(false);
  useEffect(()=>{
    let live=true;set(false);fail('');
    Promise.all([image(course.logo),image(course.qr)]).then(([logo,qr])=>{
      if(live&&canvas.current){drawPoster(canvas.current,course,offset,logo,qr);set(true);}
    }).catch(()=>{if(live)fail('海报绘制失败，请检查上传的图片。');});
    return ()=>{live=false;};
  },[course,offset]);
  return <div className="courseCanvas">
    <canvas ref={canvas} aria-label={`课程海报预览 第${offset/10+1}张`}/>
    {error&&<p role="alert">{error}</p>}
    <button className="primary" disabled={!ready||!valid} onClick={()=>canvas.current?.toBlob(blob=>{
      if(blob)download(blob,`${course.title}-${course.layout}-${offset/10+1}.png`);else fail('导出失败，请重新生成。');
    })}><Download size={16}/>下载{course.lessons.length>10?`第 ${offset/10+1} 张`:''}海报 PNG</button>
  </div>;
}

type Saved={id:number;title:string};
export default function Courses(){
  const [course,set]=useState<Course>(fresh),[count,number]=useState('7');
  const [history,list]=useState<Saved[]>([]),[saved,remember]=useState(0),[product,link]=useState(0);
  const [busy,wait]=useState(''),[error,fail]=useState(''),[adjust,say]=useState('');
  const [previous,undo]=useState<Course>();
  const request=useRef<AbortController|null>(null);
  useEffect(()=>{
    const ctrl=new AbortController();
    api('courses',undefined,ctrl.signal).then(r=>r.json()).then(rows=>list(old=>[...old,...rows.filter((r:Saved)=>!old.some(x=>x.id===r.id))]))
      .catch(()=>{if(!ctrl.signal.aborted)fail('暂时无法读取历史课程');});
    return ()=>{ctrl.abort();request.current?.abort();};
  },[]);
  const rows=course.lessons,n=Number(count);
  const validCount=Number.isInteger(n)&&n>=1&&n<=40;
  const basics=!!(course.title.trim()&&course.subject.trim()&&course.grade.trim());
  const valid=basics&&!!rows.length&&rows.every(l=>l.topic.trim()&&l.focus.trim());
  const dated=course.layout!=='上课时间表'||rows.every(l=>l.date.trim());
  const cap=course.minutes===90?1600:course.minutes===105?1900:2200;
  function update(changes:Partial<Course>){set({...course,...changes});remember(0);link(0);fail('');}
  function edit(i:number,d:Partial<Lesson>){update({lessons:rows.map((v,j)=>j===i?{...v,...d}:v)});}
  function replace(lessons:Lesson[]){update({lessons});number(String(lessons.length));}
  function move(i:number,delta:number){const next=rows.slice();[next[i],next[i+delta]]=[next[i+delta],next[i]];replace(next);}
  async function run(label:string,fn:()=>Promise<void>){
    if(busy)return;wait(label);fail('');
    try{await fn();}catch(e){if((e as Error).name!=='AbortError')fail((e as Error).message);}finally{wait('');}
  }
  function generate(refine=false){
    if(rows.length&&!refine&&!confirm('重新规划将替换当前课次。可撤回本次生成，是否继续？'))return;
    run('规划中',async()=>{
      const {title,grade,subject,goal,minutes}=course;
      const controller=request.current=new AbortController();
      const result=await (await api('courses/plan',{title,grade,subject,goal,minutes,count:refine?rows.length:n,previous:refine?rows:[],adjust:refine?adjust:''},controller.signal)).json();
      undo(course);replace(result.lessons);say('');
    });
  }
  async function save(){
    if(saved)return saved;
    const {id}=await (await api('courses',course)).json();
    list(old=>[{id,title:course.title},...old]);remember(id);return id;
  }
  function load(id:number){
    if(!saved&&(course.title||rows.length||course.goal||course.logo||course.qr)&&!confirm('当前内容尚未保存，确认切换课程？'))return;
    run('读取中',async()=>{
      const data=id?await (await api('courses/'+id)).json():{course:fresh(),product:0};
      set(data.course);number(String(data.course.lessons.length||7));remember(id);link(data.product||0);undo(undefined);say('');
    });
  }
  function upload(file:File,key:'logo'|'qr'){
    run('处理图片',async()=>{
      if(!['image/jpeg','image/png'].includes(file.type)||file.size>5*1024*1024)throw Error('请上传 5 MB 以内的 PNG 或 JPG 图片。');
      const src=URL.createObjectURL(file);
      try{
        const img=await image(src);if(!img)return;
        const c=document.createElement('canvas');const k=Math.min(1,320/Math.max(img.width,img.height));
        c.width=Math.max(1,Math.round(img.width*k));c.height=Math.max(1,Math.round(img.height*k));
        c.getContext('2d')!.drawImage(img,0,0,c.width,c.height);update({[key]:c.toDataURL()});
      }finally{URL.revokeObjectURL(src);}
    });
  }
  function field(key:'title'|'grade'|'subject'|'org'|'contact'|'teacher',label:string,max:number,hint=''){
    return <label>{label}<input maxLength={max} value={course[key]} placeholder={hint} onChange={e=>update({[key]:e.target.value})}/></label>;
  }
  return <div className="coursePage">
    <div className="courseBar"><h2>课程规划</h2><select aria-label="历史课程" value={saved} disabled={!!busy} onChange={e=>load(Number(e.target.value))}>
      <option value={0}>历史课程 · {history.length}</option>{history.map(s=><option key={s.id} value={s.id}>#{s.id}　{s.title}</option>)}</select>
      <button className="outline" disabled={!!busy} onClick={()=>load(0)}><Plus size={16}/>新建</button></div>
    <p>先排课，再下载家长海报。无需创建商品或制作课件。</p>
    <div role="status" className="courseStatus">{error||busy}{busy==='规划中'&&<button onClick={()=>request.current?.abort()}>取消规划</button>}</div>
    <div className="courseGrid">
    <fieldset disabled={!!busy}>
      <section className="panel"><h3>课程信息</h3>
        {field('title','课程名称',36,'例如：暑期阅读与写作提升班')}
        <div className="coursePair">{field('subject','学科',16)}{field('grade','适用年级',16,'例如：七升八')}
        <label>计划课次<input type="number" min="1" max="40" value={count} onChange={e=>number(e.target.value)}/></label>
        <label>每次课时<select value={course.minutes} onChange={e=>update({minutes:Number(e.target.value)})}>{[90,105,120].map(m=><option key={m} value={m}>{m} 分钟</option>)}</select></label></div>
        <label>教学目标与要求（选填）<textarea rows={2} value={course.goal} maxLength={500} placeholder="学生基础、教材版本、希望重点提升的能力…" onChange={e=>update({goal:e.target.value})}/></label>
        <div className="courseBar"><button className="primary" disabled={!basics||!validCount} onClick={()=>generate()}><Sparkles size={16}/>{rows.length?'重新规划':'AI 规划课程'}</button>
        <button className="outline" disabled={!validCount} onClick={()=>{
          if(n<rows.length&&!confirm('将移除末尾多出的课次，继续吗？'))return;
          replace(Array.from({length:n},(_,i)=>rows[i]||emptyLesson()));
        }}>{rows.length?'应用课次数':'手动排课'}</button></div>
        <small>{!validCount?'请输入 1–40 次课。':rows.length&&n!==rows.length?'课次数尚未应用，海报按下方实际课表生成。':'每课一个重点，预留互动、讲评和休息时间。'}</small>
      </section>
      {!!rows.length&&<section className="panel"><h3>课次安排 · {rows.length} 次</h3>
        <div className="courseBar"><input value={adjust} placeholder="例如：第 3 课改成文言文，其他不变" maxLength={400} onChange={e=>say(e.target.value)}/>
        <button className="outline" disabled={!valid||!adjust.trim()} onClick={()=>generate(true)}>AI 微调</button>
        {previous&&<button onClick={()=>{replace(previous.lessons);undo(undefined);}}>撤回规划</button>}</div>
        {rows.map((l,i)=><div className="lessonLine" key={i}>
          <div className="courseBar"><b>第 {i+1} 课</b><input maxLength={28} placeholder="课题" aria-label={`第${i+1}课课题`} value={l.topic} onChange={e=>edit(i,{topic:e.target.value})}/>
          <button aria-label="上移" disabled={!i} onClick={()=>move(i,-1)}><ArrowUp size={16}/></button><button aria-label="下移" disabled={i===rows.length-1} onClick={()=>move(i,1)}><ArrowDown size={16}/></button>
          <button aria-label="删除课次" disabled={rows.length===1} onClick={()=>{if(confirm(`删除第 ${i+1} 课？`))replace(rows.filter((_,j)=>i!==j));}}><Trash2 size={16}/></button></div>
          <input maxLength={60} placeholder="本课重点和学习成果" value={l.focus} onChange={e=>edit(i,{focus:e.target.value})}/>
          <input maxLength={32} placeholder="上课日期与时间（时间表必填）" value={l.date} onChange={e=>edit(i,{date:e.target.value})}/>
        </div>)}
        <button disabled={rows.length>=40} onClick={()=>replace([...rows,emptyLesson()])}><Plus size={16}/>增加课次</button>
      </section>}
    </fieldset>
    <fieldset disabled={!!busy}><section className="panel coursePreview">
      <h3>家长海报</h3>
      <div className="coursePair"><label>海报内容<select value={course.layout} onChange={e=>update({layout:e.target.value})}>{layouts.map(x=><option key={x}>{x}</option>)}</select></label>
      <label>配色<select value={course.theme} onChange={e=>update({theme:Number(e.target.value)})}>{themes.map(([x],i)=><option key={x} value={i}>{x}</option>)}</select></label></div>
      <details><summary>机构、老师与二维码（选填）</summary>
        {field('org','机构名称',24)}{field('teacher','授课老师',16)}{field('contact','联系方式',32)}
        {(['logo','qr'] as const).map(k=><div key={k}><label>{k==='logo'?'机构 Logo':'二维码'}<input type="file" accept="image/jpeg,image/png" onChange={e=>{const f=e.target.files?.[0];if(f)upload(f,k);e.target.value='';}}/></label>{course[k]&&<button onClick={()=>update({[k]:''})}>移除图片</button>}</div>)}
      </details>
      {!rows.length?<div className="courseEmpty">填写左侧信息，选择 AI 规划或手动排课后预览。</div>:<>
        {!valid&&<small>请填写课程名称、学科、年级以及每次课的课题和重点。</small>}
        {!dated&&<small>请补全各课日期与时间再下载时间表。</small>}
        {Array.from({length:Math.ceil(rows.length/10)},(_,i)=><Poster course={course} offset={10*i} valid={valid&&dated} key={i}/>)}
        <div className="courseBar"><button disabled={!valid||!!saved} onClick={()=>run('保存中',save)} className="outline">{saved?'已保存':'保存新版本'}</button>
        {(['pdf','docx'] as const).map(fmt=><button key={fmt} disabled={!valid} onClick={()=>run('导出中',async()=>download(await (await api('courses/export/'+fmt,course)).blob(),course.title+'.'+fmt))}>导出{fmt==='docx'?' Word':' PDF'}</button>)}</div>
        <details><summary>选做 · 制作配套课堂讲义</summary>
          <p>每课一份，共 {rows.length} 份。每份最多 {cap} 字符、3 节、{Math.floor(course.minutes/30)} 条，含示范与练习。仅创建 PDF / Word 清单，在工坊确认后才开始制作。</p>
          {product?<Link to={`/products?id=${product}&tab=files`}>前往商品工坊查看讲义 →</Link>:<button className="outline" disabled={!valid} onClick={()=>run('创建清单中',async()=>{
            const id=await save();link((await (await api(`courses/${id}/workshop`,{})).json()).product);
          })}>保存并创建讲义清单</button>}
        </details>
      </>}
    </section></fieldset></div>
  </div>;
}
