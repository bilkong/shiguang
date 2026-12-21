import { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { ArrowRight, ChevronRight, Layers, Lightbulb, ListChecks, Plus } from 'lucide-react';
import { ToolIcon } from "./TeachingMenu";
import { Landscape } from './Art';
import { api, modes } from './data';
import type { Product } from './Products';
import { useJobs } from './Tasks';
import './home.css';

const tools = [
  ['按教材范围组卷，配套答案与解析', '开始出卷'],
  ['设计教学目标、课堂活动和板书', '开始备课'],
  ['梳理考点，制作单元或期末复习资料', '开始复习'],
  ['用图卡、故事和游戏设计亲子活动', '开始启蒙'],
  ['安排课次，制作发给家长的课程海报', '规划课程'],
  ['每日选题、生成图文笔记，记录涨粉效果', '准备今日笔记'],
];
const states = { running:'制作中', queued:'排队中', paused:'已暂停', pausing:'暂停中', failed:'制作异常', done:'制作完成', cancelled:'已取消' };
type Item = Pick<Product, 'id' | 'title'>;
const files = (id:number) => `/products?id=${id}&tab=files`;

function QueueSummary() {
  const { jobs, offline, now } = useJobs();
  const running = jobs.filter(j => j.state==='running' || j.state==='pausing');
  const waiting = jobs.filter(j => j.state==='queued');
  const paused = jobs.filter(j => j.state==='paused');
  const current = running[0] ?? waiting[0] ?? paused[0] ?? jobs.reduce<typeof jobs[number] | undefined>(
    (prev,j) => !prev || prev.ended < j.ended ? j : prev, undefined);
  const count = current?.files.filter(f=>f.state==='done').length ?? 0;
  const metrics = [[running.length, '制作中'],[waiting.length,'排队中'],[paused.length,'已暂停']];
  return <Link to="/tasks" className="deskQueue">
    <div className="deskRow"><h2><ListChecks size={22}/>任务中心</h2><span>全部任务 <ArrowRight size={15}/></span></div>
    <div className="deskCounts">{metrics.map(([n,label])=><div key={label}><b>{offline || !now ? '—' : n}</b>{label}</div>)}</div>
    {offline || !now || !current ? <p>{offline?'连接中断，正在重新连接…':!now?'正在读取任务…':'暂无制作任务，可从商品工坊开始制作。'}</p> :
      <div className="deskProgress">
        <div className="deskRow"><span title={current.title}>{current.title}</span><small className={current.state==='failed'?'deskFail':''}>{states[current.state]} · {count}/{current.files.length} 份</small></div>
        <div><i style={{width:`${100*count/current.files.length}%`}}/></div>
      </div>}
  </Link>;
}

export function Home({open,settings}:{open:(i:number)=>void; settings:()=>void}) {
  const navigate=useNavigate();
  const {jobs,offline} = useJobs();
  const [items,set] = useState<Item[]>();
  const [error,fail] = useState(false);
  useEffect(()=>{
    const controller = new AbortController();
    api('delivery',undefined,controller.signal).then(r=>r.json()).then((rows:Product[])=>{
      set(rows.slice(0,3).map(({id,title})=>({id,title})));
    }).catch(()=>{if(!controller.signal.aborted)fail(true);});
    return ()=>controller.abort();
  },[]);
  return <div className="desk">
    <div className="deskTop">
      <section className="deskStudio">
        <Landscape/>
        <h1>商品工坊</h1>
        <p>从选题策划到资料制作、推广与交付</p>
        <div><Link to="/products?id=create"><Plus size={17}/>创建商品</Link><Link to="/products">进入工坊 <ArrowRight size={16}/></Link></div>
      </section>
      <QueueSummary/>
    </div>
    <section><div className="deskRow"><h2>教学工具</h2><button onClick={settings}><Lightbulb size={16}/>配置 AI 与搜索服务</button></div>
      <div className="deskTools">{[...modes,'课程规划','小红书日更'].map((name,i)=><button key={name} className={'deskTool tone'+i} onClick={()=>i===5?navigate("/daily"):i===4?navigate("/courses"):open(i)}>
        <ToolIcon i={i}/><strong>{name}</strong><span>{tools[i][0]}</span><b>{tools[i][1]} <ArrowRight size={15}/></b>
      </button>)}</div>
    </section>
    <section><div className="deskRow"><h2>最近创建的商品</h2><Link to="/products">全部商品 <ArrowRight size={15}/></Link></div>
      <div className="deskList">{items?.length ? items.map(item=>{
        const job = !offline && jobs.filter(j=>j.key===item.id).sort((a,b)=>b.id-a.id)[0];
        return <Link key={item.id} to={files(item.id)}><Layers size={18}/><small>SG{String(item.id).padStart(4,'0')}</small>
          <strong title={item.title}>{item.title}</strong>{job&&<small className={job.state==='failed'?'deskFail':''}>{states[job.state]}</small>}
          <span>查看资料</span><ChevronRight size={16}/></Link>;
      }) : <p>{error?'商品列表读取失败':items?'还没有商品':'正在读取商品…'}{(items||error)&&<Link to={error?'/products':'/products?id=create'}>{error?'进入工坊':'创建第一个商品'} <ArrowRight size={15}/></Link>}</p>}</div>
    </section>
  </div>;
}
