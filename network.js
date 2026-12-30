const cache={}, pins={}, routes=Object.values(parts).flatMap(o=>o.wires||[]);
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
 const [x,y]=item.center;
 const scale=!routes.length && Object.keys(parts).length>12 ? 3 : 1;
 const c=await eda.sch_PrimitiveComponent.create(cache[name],100+x*scale,800-y*scale,undefined,item.rotation||0);
 await c.setState_Designator(ref).done();
 const pp=await c.getAllPins();
 if(pp.length!==item.nets.length)throw Error(ref+" pin count "+pp.length);
 pins[ref]={};
 for(const p of pp){
  let n=item.nets[entry?Object.keys(entry.pins).indexOf(String(p.pinNumber)):Number(p.pinNumber)-1];
  if(!n)throw Error(ref);
  pins[ref][p.pinNumber]=[p.x,p.y];
  if(!routes.length){
   const r=p.rotation*Math.PI/180;
   const len=scale>1?10:25;
   if(!await eda.sch_PrimitiveWire.create([p.x,p.y,p.x+Math.round(len*Math.cos(r)),p.y+Math.round(len*Math.sin(r))],n))throw Error(ref);
  }
 }
}
for(const [n,line] of routes){
 const points=[];
 for(let i=0;i<line.length;i+=2){
  const x=line[i],y=line[i+1];
  points.push(...(typeof x==="string"?pins[x][y]:[100+x,800-y]));
 }
 if(!await eda.sch_PrimitiveWire.create(points,n))throw Error(n+JSON.stringify(points));
}
return await eda.sch_Document.save();

