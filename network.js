const cache={};
for(const [ref,item] of Object.entries(parts)){
 const k=ref[0], name=k=="R"?"Res_0603":"CC0805KKX7R0BB104";
 cache[k]??=(await eda.lib_Device.search(k=="R"?name:"100nF")).find(x=>x.name===name);
 if(!cache[k])throw Error(name);
 const [x,y]=item.center;
 let c=await eda.sch_PrimitiveComponent.create(cache[k],100+x,800-y);
 await c.setState_Designator(ref).done();
 const pins=await c.getAllPins();
 for(const p of pins){
  const n=item.nets[Number(p.pinNumber)-1];
  if(!n||!await eda.sch_PrimitiveWire.create([p.x,p.y,p.x+(p.pinNumber==1?-25:25),p.y],n))throw Error(ref);
 }
}
return await eda.sch_Document.save();
