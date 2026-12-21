import {createContext, useCallback, useContext, useEffect, useRef, useState, type ReactNode} from 'react';
import {Link, NavLink} from 'react-router-dom';
import {Bell, ListChecks, ArrowUpToLine, Pause, Play, RotateCw, X} from 'lucide-react';
import {api} from './data';
import './tasks.css';

const labels = {running:'制作中',queued:'排队中',pausing:'暂停中',paused:'已暂停',failed:'异常',done:'已完成',cancelled:'已取消'};
type State = keyof typeof labels;
type Unit = {id:string; name:string; state:State; detail:string; error:string; attempt:number; due:number; saved:number; singleThrough?:number; requestStarted?:number; lastChunk?:number};
type Job = {id:number; key:number; title:string; version:number; state:State; files:Unit[]; created:number; started:number; elapsed:number; ended:number; parallel:number};
type Snapshot = {jobs:Job[]; parallel:number; more:boolean; now:number};
const context = createContext<Snapshot & {offline:boolean; reload:()=>Promise<void>}>({jobs:[],parallel:3,more:false,now:0,offline:false,reload:async()=>{}});
export const useJobs = () => useContext(context);
const active = (j:Job) => ['running','queued','pausing','paused'].includes(j.state);
const product = (key:number) => `/products?id=${key}&tab=files`;
const preview = (j:Job,f:Unit) => product(j.key)+`&edit=${encodeURIComponent(f.id)}&view=finished`;
const code = (j:Job) => 'SG'+String(j.key).padStart(4,'0');
const when = (s:number) => new Date(s*1000).toLocaleString('zh-CN',{month:'numeric',day:'numeric',hour:'2-digit',minute:'2-digit'});
function duration(s:number){
  return s>=3600 ? `${Math.floor(s/3600)} 小时 ${Math.floor(s/60)%60} 分` : `${Math.floor(s/60)} 分 ${Math.floor(s%60)} 秒`;
}
export function JobProvider({children}:{children:ReactNode}) {
  const [data,set] = useState<Snapshot>({jobs:[],parallel:3,more:false,now:0});
  const [offline,mark] = useState(false), [notice,show] = useState('');
  const serial = useRef(0), seen = useRef(new Map<number,State>());
  const reload = useCallback(async()=>{
    const id = ++serial.current;
    try {
      const next:Snapshot = await (await api('jobs')).json();
      if(id!==serial.current) return;
      const changed = next.jobs.filter(j=>['failed','done'].includes(j.state) && seen.current.get(j.id)!==j.state);
      let last=0;
      try { last=Number(localStorage.getItem('production-notice')||0); } catch { /* private browsing */ }
      const finished = changed.filter(j=>last ? j.ended>last : seen.current.has(j.id));
      if(finished.length){
        const msg = finished.map(j=>`${code(j)} ${j.state==='done'?'制作完成':'有文件制作失败'}`).join('，');
        show(msg);
        if(document.hidden && 'Notification' in window && Notification.permission==='granted'){
          try { new Notification('拾光教研',{body:msg}); } catch { /* In-app notice remains visible. */ }
        }
      }
      try { localStorage.setItem('production-notice',String(Math.max(last,next.now))); } catch { /* keep in-memory notices */ }
      seen.current = new Map(next.jobs.map(j=>[j.id,j.state]));
      mark(false); set(next);
    } catch { if(id===serial.current) mark(true); }
  },[]);
  const working = data.jobs.some(j=>active(j)&&j.state!=='paused');
  useEffect(()=>{
    let live=true, timer=0;
    async function poll(){ await reload(); if(live) timer=window.setTimeout(poll,working?1500:8000); }
    poll(); window.addEventListener('focus',reload);
    return ()=>{live=false; clearTimeout(timer); window.removeEventListener('focus',reload);};
  },[working,reload]);
  useEffect(()=>{if(notice){const timer=setTimeout(()=>show(''),9000);return ()=>clearTimeout(timer);}},[notice]);
  return <context.Provider value={{...data,offline,reload}}>{children}
    {notice && <div className="jobNotice" role="status"><Link to="/tasks" onClick={()=>show('')}>{notice} · 查看任务</Link><button aria-label="关闭通知" onClick={()=>show('')}><X size={16}/></button></div>}
  </context.Provider>;
}
export function TaskNav({busy}:{busy:boolean}) {
  const {jobs,offline} = useJobs();
  const n=jobs.filter(active).length;
  return <NavLink to="/tasks" className={({isActive})=>isActive?'selected':''} aria-disabled={busy} onClick={e=>{if(busy)e.preventDefault();}}
    title={offline?'任务中心连接中断':`${n} 个未结束任务`}>任务中心{(offline||n>0)&&<b className="jobBadge">{offline?'!':n}</b>}</NavLink>;
}
function Controls({job:j}:{job:Job}) {
  const {reload}=useJobs();
  const [busy,set]=useState(false),[error,fail]=useState('');
  async function act(action:string){
    if(action==='cancel'&&!confirm('取消本次制作？将停止当前请求，保留已保存的文件和章节。已经发出的请求仍可能计费。')) return;
    if(action==='retry' && j.state==='paused' && !confirm('继续排队中的文件并重试异常文件？将保留已完成的文件和已保存的章节，调用 AI 可能产生费用。')) return;
    set(true); fail('');
    try {await api(`jobs/${j.id}/${action}`,{}); await reload();}
    catch(e){fail((e as Error).message);}finally{set(false);}
  }
  return <div className="jobActions">
    {['running','queued'].includes(j.state)&&<><button disabled={busy} onClick={()=>act('top')}><ArrowUpToLine/>置顶</button><button disabled={busy} onClick={()=>act('pause')} title="当前章节或批次保存后暂停"><Pause/>暂停</button></>}
    {j.state==='paused'&&<button disabled={busy} onClick={()=>act('resume')}><Play/>{j.files.some(f=>f.state==='failed')?'仅继续排队文件':'继续制作'}</button>}
    {j.state==='paused'&&j.files.some(f=>f.state==='failed')&&<button disabled={busy} onClick={()=>act('retry')}><RotateCw/>继续并重试异常文件</button>}
    {j.state==='failed'&&<button disabled={busy} onClick={()=>act('retry')}><RotateCw/>重试失败文件</button>}
    {active(j)&&<button disabled={busy} onClick={()=>act('cancel')}>取消任务</button>}
    {error&&<span role="alert">{error}</span>}
  </div>;
}
function detail(f:Unit,now:number){
  if(f.state==='running') {
    const parts = [f.detail];
    if(f.singleThrough) parts.push(`已拆分，逐天制作至第 ${f.singleThrough} 天`);
    if(f.attempt) parts.push(`第 ${f.attempt} 次自动重试`);
    if(f.requestStarted) {
      const elapsed = Math.max(0, now - f.requestStarted);
      parts.push(`本次已用 ${duration(elapsed)}`);
      if(!f.lastChunk && f.detail !== '等待模型响应') parts.push('等待模型返回内容');
      if(f.lastChunk && now - f.lastChunk >= 15) parts.push(`${duration(now - f.lastChunk)}未收到新内容`);
      if(elapsed >= 240) parts.push('单次请求限时 6 分钟');
    }
    return parts.join(' · ');
  }
  if(f.due) return `${Math.max(0,Math.ceil(f.due-now))} 秒后第 ${f.attempt} 次重试`;
  return f.state==='queued'&&f.saved ? `已保存 ${f.saved} 个章节或批次` : f.detail;
}
export function WorkingFiles({job:j}:{job:Job}){
  const {now}=useJobs();
  return <section className="panel taskCard">
    <div className="jobLine"><strong>后台任务 · {labels[j.state]}</strong><Link to="/tasks">查看任务中心 →</Link></div>
    <p>{j.state==='pausing'?'当前章节或批次保存后暂停。':'可关闭浏览器，请保持电脑唤醒和服务运行。'}任务结束或取消后可编辑商品。</p>
    <Controls job={j}/><Units job={j} now={now}/>
  </section>;
}
function Units({job:j,now}:{job:Job;now:number}){
  return <div className="jobUnits">{j.files.map(f=><div key={f.id}>
    <span className={'jobState '+f.state}>{labels[f.state]}</span>
    <div><strong>{f.name}</strong><small>{detail(f,now)}</small>{f.error&&<small role="alert">{f.error}</small>}</div>
    {f.state==='done'&&<Link to={preview(j,f)} title="打开该文件当前保存的成品">预览成品</Link>}
  </div>)}</div>;
}
function Card({job:j,now}:{job:Job;now:number}){
  const done=j.files.filter(f=>f.state==='done').length;
  const running=j.files.filter(f=>f.state==='running');
  const failed=j.files.filter(f=>f.state==='failed').length;
  return <article className="panel taskCard">
    <div className="jobLine"><small>{code(j)}　·　任务 #{j.id}　·　{when(j.created)} 提交</small><span className={'jobState '+j.state}>{labels[j.state]}</span></div>
    <h3>{j.title}</h3>
    <div className="jobLine"><span>已完成 <b>{done} / {j.files.length}</b> 份原稿{failed>0&&`　${failed} 份异常`}</span><small>用时 {duration(j.elapsed+(j.started?Math.max(0,now-j.started):0))}</small></div>
    <div className="jobTrack"><i style={{width:`${100*done/j.files.length}%`}}/></div>
    {running.map(f=><small key={f.id}>{f.name}　{detail(f,now)}</small>)}
    {j.state==='pausing'&&<small>当前章节或批次保存后暂停</small>}
    <div className="jobLine"><Controls job={j}/><Link to={product(j.key)}>进入商品 →</Link></div>
    <details><summary>文件详情 · {j.files.length} 份</summary><Units job={j} now={now}/></details>
  </article>;
}
export function TaskCenter(){
  const {jobs,parallel,more,now,offline,reload}=useJobs();
  const [filter,choose]=useState('全部'),[error,fail]=useState('');
  const [older,add]=useState<Job[]>([]),[end,finish]=useState(false);
  const [permission,grant]=useState('Notification' in window?Notification.permission:'unsupported');
  const history=older.filter(j=>!jobs.some(k=>k.id===j.id));
  const all=[...jobs,...history];
  const visible=all.filter(j=>filter==='全部'||(filter==='进行中'?active(j):filter==='历史记录'?!active(j):filter==='异常'?j.files.some(f=>f.state==='failed'):filter===labels[j.state]));
  const units=jobs.filter(active).flatMap(j=>j.files);
  async function update(fn:()=>Promise<void>){fail('');try{await fn();}catch(e){fail((e as Error).message);}}
  return <div className="taskPage">
    <div className="jobLine"><div><h2>任务中心</h2><small>商品工坊 · 后台制作</small></div><div className="jobActions">
      {permission==='default'&&<button onClick={()=>update(async()=>grant(await Notification.requestPermission()))}><Bell/>开启桌面通知</button>}
      <label>全局并发 <select value={parallel} onChange={e=>{const n=Number(e.target.value);update(async()=>{await api('jobs/limit',{parallel:n});await reload();});}}>{[1,2,3,4].map(n=><option key={n} value={n}>{n} 份</option>)}</select></label>
    </div></div>
    <div className="jobStats">{[['制作中的原稿',units.filter(f=>f.state==='running').length],['等待中的原稿',units.filter(f=>f.state==='queued').length],['已暂停任务',jobs.filter(j=>j.state==='paused').length],['近期异常任务',jobs.filter(j=>j.files.some(f=>f.state==='failed')).length]].map(([k,n])=><div key={k}><small>{k}</small><b>{n}</b></div>)}</div>
    <small>空位自动补充，置顶优先分配下一个空位。关闭浏览器后仍会制作，请保持本机服务运行。关联答案随原稿生成。</small>
    <div className="jobActions">{['全部','进行中','排队中','已暂停','异常','历史记录'].map(x=><button key={x} aria-pressed={filter===x} onClick={()=>choose(x)}>{x}</button>)}</div>
    {(offline||error)&&<p role="alert">{offline?'无法连接任务服务，正在重连…':error}</p>}
    {visible.map(j=><Card job={j} key={j.id} now={now}/>)}
    {!visible.length&&<section className="panel jobEmpty"><ListChecks size={38}/><h3>{now?'暂无符合条件的任务':'正在读取任务…'}</h3><Link to="/products">去商品工坊制作资料 →</Link></section>}
    {more&&!end&&<button onClick={()=>update(async()=>{const before=all.filter(j=>!active(j)).at(-1)?.id; const page:Snapshot=await (await api(`jobs?before=${before}`)).json();add([...history,...page.jobs]);finish(!page.more);})}>加载更早记录</button>}
  </div>;
}
