const cache={}, pins={}, routes=Object.values(parts).flatMap(o=>o.wires||[]);
const geo={}, plan={}, occupied=[];
const entries=Object.entries(parts);
const xs=entries.map(([,o])=>o.center[0]),ys=entries.map(([,o])=>o.center[1]);
const xmin=Math.min(...xs),xmax=Math.max(...xs),ymin=Math.min(...ys),ymax=Math.max(...ys);
// Default landscape A4, Y up. Keep the lower right title table clear.
const scale=Math.min(1,970/Math.max(1,xmax-xmin),620/Math.max(1,ymax-ymin));
const snap=x=>Math.round(x/5)*5;
const target=([x,y])=>[snap(550+(x-(xmin+xmax)/2)*scale),snap(445-(y-(ymin+ymax)/2)*scale)];
const routed=(x,y)=>[100+x,800-y];
for(const [ref,item] of Object.entries(parts)){
 const k=ref[0], name=item.device||(k=="U"?"NE555P":k=="R"?"Res_0603":"CC0805KKX7R0BB104");
 const entry=library[name];
 if(entry && !cache[name]){
  for(const q of [name,entry.name]){
   cache[name]=(await eda.lib_Device.search(q)).find(x=>x.supplierId===name && x.footprintName===entry.package);
   if(cache[name])break;
  }
  if(!cache[name])throw Error("Missing exact package "+name);
 }
 cache[name]??=(await eda.lib_Device.search(name==="CC0805KKX7R0BB104"?"100nF":name)).find(x=>x.name===name);
 if(!cache[name])throw Error(name);
 if(routes.length){plan[ref]={point:routed(...item.center)};continue;}
 const dev=cache[name];
 geo[name]??=await eda.lib_Symbol.getGeometry(dev.symbolUuid,dev.symbol?.libraryUuid||dev.libraryUuid);
 const g=geo[name];
 if(!g?.fullBBox||!g.bodyBBox)throw Error(ref+" missing symbol geometry");
 const rotate=(x,y)=>{
  if(item.mirror)x=-x;
  for(let i=0;i<(item.rotation||0);i+=90)[x,y]=[-y,x];
  return [x,y];
 };
 const b=g.bodyBBox,f=g.fullBBox;
 const offset=rotate((b.minX+b.maxX)/2,(b.minY+b.maxY)/2);
 const a=rotate(f.minX,f.minY),d=rotate(f.maxX,f.maxY);
 const pad=12;
 const bounds=[Math.min(a[0],d[0])-pad,Math.min(a[1],d[1])-pad,
               Math.max(a[0],d[0])+pad,Math.max(a[1],d[1])+pad];
 const goal=target(item.center).map((x,i)=>snap(x-offset[i]));
 plan[ref]={goal,bounds,area:(bounds[2]-bounds[0])*(bounds[3]-bounds[1])};
}
if(!routes.length){
 const groups=[],used=new Set();
 for(const ref of Object.keys(plan)){
  if(used.has(ref))continue;
  const p=plan[ref],item=parts[ref],axis=(item.rotation||0)%180===0?1:0;
  let members=[ref];
  if(item.nets.length===2){
   const aligned=Object.keys(plan).filter(k=>!used.has(k)&&parts[k].nets.length===2&&
    (parts[k].rotation||0)%180===(item.rotation||0)%180&&
    Math.abs(plan[k].goal[1-axis]-p.goal[1-axis])<=5)
    .sort((a,b)=>parts[a].center[axis]-parts[b].center[axis]);
   if(axis)aligned.reverse();
   let i=aligned.indexOf(ref),j=i;
   const gap=k=>plan[aligned[k+1]].goal[axis]-plan[aligned[k]].goal[axis];
   while(i>0&&gap(i-1)<=55)i--;
   while(j+1<aligned.length&&gap(j)<=55)j++;
   members=aligned.slice(i,j+1);
  }
  let prev;
  for(const k of members){
   used.add(k);
   const a=plan[k];
   a.base=[...p.goal];
   a.base[axis]=a.goal[axis];
   if(prev)a.base[axis]=Math.max(a.base[axis],prev.base[axis]+5*Math.ceil((prev.bounds[axis+2]-a.bounds[axis])/5));
   prev=a;
  }
  const bounds=[0,1,2,3].map(i=>(i<2?Math.min:Math.max)(...members.map(k=>plan[k].bounds[i]+plan[k].base[i%2]-p.goal[i%2])));
  groups.push({ref,members,bounds,goal:p.goal,area:(bounds[2]-bounds[0])*(bounds[3]-bounds[1])});
 }
 for(const {ref,members,goal:[tx,ty],bounds:[l,b,r,t]} of groups.sort((a,b)=>b.area-a.area)){
  const p={};
  let best=Infinity;
  // Search nearby grid points, keeping the larger symbols in place first.
  for(let rad=0;rad<=1200 && rad*rad<=best;rad+=5){
   for(let dx=-rad;dx<=rad;dx+=5){
    for(let dy=-rad;dy<=rad;dy+=Math.abs(dx)===rad?5:2*rad){
     const score=dx*dx+dy*dy;
     if(score>=best)continue;
     const x=tx+dx,y=ty+dy,L=x+l,B=y+b,R=x+r,T=y+t;
     if(L<20||R>1150||B<20||T>805||(R>450&&B<205))continue;
     if(occupied.some(([u,v,w,h])=>L<w&&R>u&&B<h&&T>v))continue;
     best=score;p.point=[x,y];p.rect=[L,B,R,T];
    }
   }
  }
  if(!p.point)throw Error(ref+" A4 layout full");
  occupied.push(p.rect);
  for(const k of members){
   const a=plan[k];
   a.point=[a.base[0]+p.point[0]-tx,a.base[1]+p.point[1]-ty];
   a.rect=a.bounds.map((v,i)=>v+a.point[i%2]);
  }
 }
}
for(const [ref,item] of entries){
 const name=item.device||(ref[0]=="U"?"NE555P":ref[0]=="R"?"Res_0603":"CC0805KKX7R0BB104");
 const entry=library[name];
 const c=await eda.sch_PrimitiveComponent.create(cache[name],...plan[ref].point,undefined,item.rotation||0,!!item.mirror);
 await c.setState_Designator(ref).done();
 const pp=await c.getAllPins();
 if(pp.length!==item.nets.length)throw Error(ref+" pin count "+pp.length);
 if(!routes.length){
  for(const pin of geo[name].pins){
   const actual=pp.find(p=>String(p.pinNumber)===String(pin.pinNumber));
   let x=item.mirror?-pin.x:pin.x,y=pin.y;
   for(let i=0;i<(item.rotation||0);i+=90)[x,y]=[-y,x];
   const [u,v]=plan[ref].point;
   if(!actual||Math.hypot(actual.x-u-x,actual.y-v-y)>.1)
    throw Error(ref+" pin geometry mismatch "+pin.pinNumber);
  }
 }
 pins[ref]={};
 plan[ref].pinPositions=pins[ref];
 for(const p of pp){
  let n=item.nets[entry?Object.keys(entry.pins).indexOf(String(p.pinNumber)):Number(p.pinNumber)-1];
  if(!n)throw Error(ref);
  pins[ref][p.pinNumber]=[p.x,p.y];
  if(!routes.length){
   const r=p.rotation*Math.PI/180;
   const len=10;
   if(!await eda.sch_PrimitiveWire.create([p.x,p.y,p.x+Math.round(len*Math.cos(r)),p.y+Math.round(len*Math.sin(r))],n))throw Error(ref);
  }
 }
}
for(const [n,line] of routes){
 const points=[];
 for(let i=0;i<line.length;i+=2){
  const x=line[i],y=line[i+1];
  points.push(...(typeof x==="string"?pins[x][y]:routed(x,y)));
 }
 if(!await eda.sch_PrimitiveWire.create(points,n))throw Error(n+JSON.stringify(points));
}
return (await eda.sch_Document.save())?plan:false;

