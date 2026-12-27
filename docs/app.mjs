import { fixture } from './fixture.mjs';
const stop = new Set('what when where who which was were the a an is in did to for of and'.split(' '));
export function words(value){return new Set((value.toLowerCase().match(/[\p{L}\p{N}_]+/gu)||[]).filter(x=>!stop.has(x)));}
export function searchExcerpts(query, segments=fixture.segments, k=4){
 const terms=words(query);return segments.map((segment,index)=>({segment,index,score:[...words(segment.text)].filter(w=>terms.has(w)).length})).filter(x=>x.score>0).sort((a,b)=>b.score-a.score||a.index-b.index).slice(0,k);
}
export function stamp(seconds){const value=Math.max(0,Math.floor(seconds));return [Math.floor(value/3600),Math.floor(value/60)%60,value%60].map(x=>String(x).padStart(2,'0')).join(':');}
export function range(segment){return stamp(segment.start)+'–'+stamp(Math.ceil(segment.end));}
if(typeof document!=='undefined'){
 const byId=id=>document.getElementById(id), txt=(id,value)=>{byId(id).textContent=value;};
 txt('meeting-title',fixture.title);txt('meeting-summary',fixture.summary);txt('window-count',fixture.segments.length);txt('duration',stamp(Math.max(...fixture.segments.map(s=>s.end))));txt('actions',fixture.action_items);txt('decisions',fixture.key_decisions);txt('questions',fixture.open_questions);
 const timeline=byId('timeline');
 fixture.segments.forEach((segment,index)=>{const li=document.createElement('li');li.id='segment-'+index;const t=document.createElement('span');t.className='time';t.textContent=range(segment);const p=document.createElement('p');p.textContent=segment.text;li.append(t,p);timeline.append(li);});
 function update(query){const hits=searchExcerpts(query);const container=byId('results');container.replaceChildren();timeline.querySelectorAll('li').forEach(el=>el.classList.remove('active'));txt('result-status',hits.length?hits.length+' source excerpt'+(hits.length===1?'':'s')+' found. Matching transcript windows are highlighted.':'No matching keyword evidence in the synthetic transcript.');
 hits.forEach(({segment,index})=>{const article=document.createElement('article');article.className='match';const t=document.createElement('a');t.className='time';t.href='#segment-'+index;t.textContent=range(segment)+' · excerpt '+(index+1);const p=document.createElement('p');p.textContent=segment.text;article.append(t,p);container.append(article);byId('segment-'+index).classList.add('active');});
 }
 byId('search-form').addEventListener('submit',event=>{event.preventDefault();update(byId('query').value.trim());});
 document.querySelectorAll('.suggestions button').forEach(button=>button.addEventListener('click',()=>{byId('query').value=button.textContent;update(button.textContent);}));
 byId('download').addEventListener('click',()=>{const blob=new Blob([fixture.segments.map(s=>'['+range(s)+'] '+s.text).join('\n')+'\n'],{type:'text/plain'});const url=URL.createObjectURL(blob);const a=document.createElement('a');a.href=url;a.download='synthetic-meeting-transcript.txt';a.click();setTimeout(()=>URL.revokeObjectURL(url),0);});
}
