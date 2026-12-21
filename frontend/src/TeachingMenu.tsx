import {useEffect,useRef,useState} from 'react';
import {Link,useLocation} from 'react-router-dom';
import {CalendarDays,ChevronDown,NotebookPen} from 'lucide-react';
import {Stationery} from './Art';
import {pages} from './routes';
import {modes} from './data';

export function ToolIcon({i}:{i:number}){
  return i===5?<NotebookPen color="#ce515b" size={42}/>:i===4?<CalendarDays className="courseCalendar" size={46}/>:<Stationery id={i}/>;
}
export function TeachingMenu({busy}:{busy:boolean}){
  const [shown,show]=useState(false);
  const node=useRef<HTMLDivElement>(null), toggle=useRef<HTMLButtonElement>(null);
  const hover=useRef(0);
  const {pathname}=useLocation();
  const paths=[...pages,'/courses','/daily'],names=[...modes,'课程规划','小红书日更'];
  const current=paths.findIndex(p=>pathname===p||pathname.startsWith(p+'/'));
  useEffect(()=>{clearTimeout(hover.current);show(false);},[pathname,busy]);
  useEffect(()=>{
    function outside(e:PointerEvent){if(!node.current?.contains(e.target as Node))show(false);}
    document.addEventListener('pointerdown',outside);
    return ()=>{clearTimeout(hover.current);document.removeEventListener('pointerdown',outside);};
  },[]);
  return <div className="teachMenu" ref={node}
    onPointerEnter={e=>{if(e.pointerType==='mouse'&&!busy)hover.current=window.setTimeout(()=>show(true),220);}}
    onPointerLeave={e=>{clearTimeout(hover.current);if(e.pointerType==='mouse'&&!node.current?.contains(document.activeElement))show(false);}}
    onBlur={e=>{if(!e.currentTarget.contains(e.relatedTarget))show(false);}}
    onKeyDown={e=>{if(e.key==='Escape'){clearTimeout(hover.current);show(false);toggle.current?.focus();}}}>
    <button ref={toggle} className={current>=0?'selected':''} disabled={busy} aria-expanded={shown} aria-controls="teaching-links" onClick={()=>{clearTimeout(hover.current);show(!shown);}}>{names[current]||'教学工具'} <ChevronDown size={16}/></button>
    {shown&&<div id="teaching-links">{paths.map((p,i)=><Link key={p} to={p} onClick={()=>show(false)} aria-current={current===i?'page':undefined}>
      <ToolIcon i={i}/><div>{names[i]}<small>{['试卷与答案','教案与课堂活动','考点与专项练习','亲子互动与启蒙','课次安排与家长海报','选题、图文与发布复盘'][i]}</small></div>
    </Link>)}</div>}
  </div>;
}
