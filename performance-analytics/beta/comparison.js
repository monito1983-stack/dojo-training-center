'use strict';
(()=>{
 const tabs = [...byId('tabs').querySelectorAll('button')];
 const pair = [null,null];
 const palette = ['#00e5f5','#ff35c8'];
 const display = code=>divisions[code] || code;
 const pp = n=>isNum(n) ? (n>0?'+':'')+fmt(n)+' pp' : '—';
 const names = ()=>pair.map(a=>a.name);
 const identity = name=>name.normalize('NFKC').toLowerCase().match(/[\p{L}\p{N}]+/gu)?.sort().join(' ');

 function activate(i) {
  tabs.forEach((tab,k)=>{
   tab.setAttribute('aria-selected',String(k===i));
   tab.tabIndex=k===i?0:-1;
   byId(tab.getAttribute('aria-controls')).hidden=k!==i;
  });
  byId('athlete').parentElement.hidden=Boolean(i);
  if(i && !pair[0] && matches.length && !byId('name-0').value) {
   byId('name-0').value=dataset.athlete_query;
   select(0,dataset);
  }
  byId(i?'compare':'individual').scrollIntoView({block:'start'});
 }
 tabs.forEach((tab,i)=>{
  tab.onclick=()=>activate(i);
  tab.onkeydown=e=>{
   if(!['ArrowLeft','ArrowRight','Home','End'].includes(e.key))return;
   e.preventDefault();
   const k=e.key==='Home'?0:e.key==='End'?1:1-i;
   tabs[k].focus();activate(k);
  };
 });

 function select(i,report) {
  const name=report.athlete_query, list=normalize(report);
  const excluded=report.ambiguous_matches?.length;
  const status=byId('found-'+i);
  if(!list.length) {
   status.textContent=excluded?'Solo corrispondenze ambigue. Verifica nome e codice IT.':'Nessuna gara trovata. Verifica il nome completo.';
   return;
  }
  if(pair[1-i]?.key===identity(name)){
   status.textContent='Seleziona un atleta diverso.';return;
  }
  pair[i]={name,key:identity(name),list,coverage:report.coverage};
  status.textContent=name+' · '+list.length+' gare'+(excluded?' · '+excluded+' omonimie escluse':'');
  if(pair.every(Boolean)){
   for(const [id,values] of [
    ['season',pair.flatMap(a=>[...a.coverage.filter(c=>c.archive_gare).map(c=>c.year),...a.list.map(m=>m.year)])],
    ['discipline',pair.flatMap(a=>a.list.map(m=>m.division))]
   ]){
    const box=byId(id);
    box.length=1;
    for(const code of [...new Set(values)].sort()) add('option',display(code),box).value=code;
   }
   reset();
   byId('compare-data').hidden=false;
   render();
  }
 }

 pair.forEach((_,i)=>{
  const form=add('form',null,byId('searches'),'lookup');
  const label=add('label','Atleta '+(i+1),form);
  const input=add('input',null,label);
  input.id='name-'+i;input.required=true;input.maxLength=100;
  input.autocomplete='off';input.placeholder='Nome e cognome';
  const button=add('button','Cerca',form,'utility');
  const status=add('p',null,form,'note');status.id='found-'+i;status.setAttribute('role','status');
  let pending;
  function clear(){
   pending?.abort();
   pair[i]=null;status.textContent='';byId('compare-data').hidden=true;
   button.disabled=false;
  }
  input.oninput=clear;
  form.onsubmit=async e=>{
   e.preventDefault();clear();
   const request=pending=new AbortController();
   button.disabled=true;status.textContent='Ricerca in corso…';
   const timer=setTimeout(()=>request.abort(),15000);
   try {
    const response=await fetch('/api/search',{method:'POST',headers:{'content-type':'application/json'},
      body:JSON.stringify({name:input.value.trim()}),signal:request.signal});
    const report=await response.json();
    if(!response.ok)throw new Error(report.error);
    if(request===pending && !request.signal.aborted)select(i,report);
   }catch(error){
    if(request===pending)status.textContent=request.signal.aborted?'Ricerca interrotta. Riprova.':error.message;
   }finally{
    clearTimeout(timer);
    if(request===pending)button.disabled=false;
   }
  };
 });

 const filters=['season','discipline','from','to'];
 function reset(){filters.forEach(id=>byId(id).value='');}
 byId('reset-period').onclick=()=>{reset();render();};
 filters.forEach(id=>byId(id).onchange=render);

 function render(){
  const [year,division,from,to]=filters.map(id=>byId(id).value);
  const invalid=from && to && from>to;
  byId('period-status').textContent=invalid?'La data iniziale deve precedere o coincidere con quella finale.':'';
  byId('compare-results').hidden=Boolean(invalid);
  if(invalid)return;
  const lists=pair.map(a=>a.list.filter(m=>inPeriod(m,{year,division,from,to})));
  if(from || to){
   const omitted=pair.map(a=>a.list.filter(m=>inPeriod(m,{year,division}) && !m.matchDate).length);
   byId('period-status').textContent='Gare senza data di fine verificata, escluse dall’intervallo · '+omitted.join(' / ');
  }
  const metrics=byId('metrics'),summary=byId('summary');
  metrics.replaceChildren();summary.replaceChildren();
  const values=lists.map(stats);
  values.forEach((v,i)=>{
   const card=add('article',null,metrics,'metric');
   add('h3',pair[i].name,card);
   add('strong',pct(v.average),card);
   add('span','Media Benchmark',card,'note');
   const dl=add('dl',null,card);
   for(const [title,value] of [
    ['Variazione',pp(v.change)],['Dev. standard',isNum(v.spread)?fmt(v.spread)+' pp':'—'],
    ['Gare analizzate',v.count+' / '+v.total],['Copertura',pct(v.coverage)]
   ]){add('dt',title,dl);add('dd',value,dl);}
   add('p',v.divisions.map(display).join(' · ') || 'Nessuna gara con questi filtri.',card,'note');
   if(v.first)add('p',dateLabel(v.first)+(v.last!==v.first?' – '+dateLabel(v.last):''),card,'note');
   if(v.small)add('p','Meno di 3 concorrenti con Verify completo nella divisione in '+v.small+' gare.',card,'warning');
   if(v.reasons.length)add('p','Esclusioni per '+v.reasons.join(', ')+'.',card,'note');
  });
  const [a,b]=values;
  const write=text=>add('p',text,summary);
  if([a.average,b.average].every(isNum)){
   const diff=a.average-b.average;
   write(Math.abs(diff)<.005?'Media relativa alla pari.':'Media relativa più alta per '+pair[diff>0?0:1].name+' (+'+fmt(Math.abs(diff))+' pp).');
  }else write('Media non confrontabile. Serve almeno una gara con Benchmark per atleta.');
  if([a.change,b.change].every(isNum)){
   const best=Math.max(a.change,b.change);
   if(best<=0)write('Nessun incremento fra prima e ultima data.');
   else if(Math.abs(a.change-b.change)<.005)write('Progressione equivalente.');
   else write('Progressione più marcata per '+pair[a.change>b.change?0:1].name+' ('+pp(best)+').');
  }else write('Per confrontare la progressione servono almeno due date valide per atleta.');
  if([a.spread,b.spread].every(isNum)){
   write(Math.abs(a.spread-b.spread)<.005?'Regolarità equivalente.':'Risultati più regolari per '+pair[a.spread<b.spread?0:1].name+' (deviazione standard minore).');
  }else write('Regolarità non confrontabile con meno di due risultati per atleta.');
  const warnings=[];
  if(new Set([...a.divisions,...b.divisions]).size>1)warnings.push('divisioni diverse o miste');
  if(a.count!==b.count)warnings.push('campioni diversi ('+a.count+' e '+b.count+' gare)');
  if(Math.min(a.count,b.count)<3)warnings.push('campione ridotto');
  if(a.first && b.first && (a.first!==b.first || a.last!==b.last))warnings.push(a.last<b.first || b.last<a.first?'periodi senza sovrapposizione':'periodi diversi');
  if(a.small || b.small)warnings.push('riferimenti basati su divisioni poco rappresentate nel Verify');
  if(values.some(v=>v.total>v.count))warnings.push('copertura parziale dei risultati o dei riferimenti');
  if(warnings.length)add('p','Cautela nel confronto · '+warnings.join(' · ')+'.',summary,'warning');
  add('p','Solo gare con HF e punti massimi ufficiali per tutti gli stage. Copertura sulle gare confermate nel Verify, esclusi i casi ambigui.',summary,'note');
  chart(values);
  const seasons=byId('seasons');seasons.replaceChildren();
  for(const option of [...byId('season').options].slice(1)){
   if(year && option.value!==year)continue;
   const cols=lists.map(list=>stats(list.filter(m=>String(m.year)===option.value)));
   const row=add('div',null,seasons,'season');
   add('h3',option.value,row);
   cols.forEach((v,i)=>{
    const col=add('div',null,row);
    add('span',pair[i].name,col);
    add('b',pct(v.average),col);
    add('p','Δ '+pp(v.change),col);
    add('p',v.count+'/'+v.total+' gare · '+pct(v.coverage),col,'note');
   });
  }
  common(sharedMatches(...lists));
 }

 function common(rows) {
  const box=byId('common');box.replaceChildren();
  const valid=rows.filter(row=>row.every(m=>isNum(m.score)));
  const gap=mean(valid.map(([a,b])=>a.score-b.score));
  byId('common-note').textContent=rows.length
    ? valid.length+' su '+rows.length+' gare nella stessa divisione con entrambi i Benchmark.'+
      (valid.length?' Scarto medio ('+names().join(' meno ')+') · '+pp(gap):'')
    :'Nessuna gara condivisa nella stessa divisione con questi filtri.';
  if(!rows.length)return;
  const heading=add('div',null,box,'versus');
  for(const label of ['Gara',...names(),'Δ (pp)'])add('b',label,heading);
  for(const [a,b] of rows.reverse()){
   const row=add('div',null,box,'versus');
   const label=add('span',dateLabel(a.matchDate)+' · '+a.division,row);
   add('small',a.title||'Gara '+a.match_id,label);
   add('span',pct(a.score),row);add('span',pct(b.score),row);
   add('span',isNum(a.score)&&isNum(b.score)?fmt(a.score-b.score):'—',row);
  }
 }

 function chart(values){
  const graph=byId('pair-chart'), legend=byId('pair-legend'), info=byId('point');
  graph.replaceChildren();legend.replaceChildren();
  const points=values.flatMap(v=>v.dated);
  graph.style.display=points.length?'block':'none';
  byId('pick-point').hidden=!points.length;
  info.textContent=points.length?'':'Nessun Benchmark con data di gara verificata.';
  if(!points.length)return;
  const width=Math.max(280,graph.clientWidth), height=260;
  graph.setAttribute('viewBox','0 0 '+width+' '+height);
  const time=m=>Date.parse(m.matchDate);
  const min=Math.min(...points.map(time)),max=Math.max(...points.map(time));
  const floor=Math.max(0,Math.floor((Math.min(...points.map(m=>m.score))-5)/10)*10);
  const x=m=>min===max?width/2:44+(width-60)*(time(m)-min)/(max-min);
  const y=m=>220-196*(m.score-floor)/(100-floor);
  for(let k=0;k<=4;k++){
   const line=24+49*k;
   graph.append(svg('line',{x1:42,y1:line,x2:width-12,y2:line,stroke:k?'#403751':'#9162ff','stroke-dasharray':k?'none':'5 5'}));
   graph.append(svg('text',{x:36,y:line+4,'text-anchor':'end'},fmt(100-(100-floor)*k/4,0)+'%'));
  }
  for(const stamp of new Set([min,max])){
   graph.append(svg('text',{x:stamp===min?42:width-12,y:248,'text-anchor':stamp===min?'start':'end'},dateLabel(new Date(stamp).toISOString().slice(0,10))));
  }
  const targets=[], details=[];
  values.forEach((v,i)=>{
   const color=palette[i];
   add('span',pair[i].name+' · '+v.dated.length+' gare',legend).style.setProperty('--key',color);
   for(const code of v.divisions){
    const line=v.dated.filter(m=>m.division===code);
    if(line.length>1)graph.append(svg('polyline',{points:line.map(m=>x(m)+','+y(m)).join(' '),fill:'none',stroke:color,'stroke-width':2,'stroke-dasharray':i?'7 3':'none'}));
   }
   for(const m of v.dated){
    const label=pair[i].name+' · '+pct(m.score)+' · '+dateLabel(m.matchDate)+' · '+display(m.division)+' · '+(m.title||'Gara '+m.match_id);
    const dot=svg('circle',{cx:x(m),cy:y(m),r:i?4:6,fill:color,stroke:'#10151e','stroke-width':1.5});
    const target=svg('circle',{cx:x(m),cy:y(m),r:12,fill:'transparent',role:'button',tabindex:0,'aria-label':label});
    const show=()=>{info.textContent=label;info.style.borderColor=color;};
    details.push({date:m.matchDate,label,show});
    target.onfocus=target.onclick=target.onpointerenter=show;
    target.onkeydown=e=>{if(['Enter',' '].includes(e.key)){e.preventDefault();show();}};
    graph.append(dot);targets.push(target);
    if(time(m)===max)show();
   }
  });
  graph.append(...targets);
  // A native picker also reaches coincident points on small touch screens.
  const picker=byId('pick-point');
  picker.length=1;
  details.sort((a,b)=>b.date.localeCompare(a.date)).forEach((item,index)=>add('option',item.label,picker).value=index);
  picker.onchange=()=>details[picker.selectedIndex-1]?.show();
 }
 let width=0;
 new ResizeObserver(entries=>{
  const next=entries[0].contentRect.width;
  if(next && next!==width && pair.every(Boolean)){width=next;render();}
 }).observe(byId('progress'));
})();
