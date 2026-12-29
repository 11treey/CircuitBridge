const counts={R:0,C:0}, ids=[];
let start=170;
async function wire(x,y,n){
 if(!await eda.sch_PrimitiveWire.create([x,500,y,500],n)) throw Error(n);
}
for(let i=0;i<parts.length;i++){
 const k=parts[i], name=k=="R"?"Res_0603":"CC0805KKX7R0BB104";
 const a=(await eda.lib_Device.search(k=="R"?name:"100nF")).find(x=>x.name===name);
 if(!a)throw Error(name);
 let c=await eda.sch_PrimitiveComponent.create(a,300+i*150,500);
 let ref=k+(++counts[k]);
 await c.setState_Designator(ref).done();
 let pins=(await c.getAllPins()).sort((a,b)=>a.x-b.x);
 if(pins.length!==2||pins.some(p=>p.y!==500))throw Error(ref);
 await wire(start,pins[0].x,i?"CB"+i:"IN");
 start=pins[1].x;
 ids.push(ref);
}
await wire(start,start+100,"OUT");
if(!await eda.sch_Document.save()) throw Error("save");
return ids;
