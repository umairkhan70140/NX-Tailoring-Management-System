import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { SourceTextModule, SyntheticModule } from 'node:vm';

const entries=new Map();
class NativeInteger { static props={}; static defaultProps={formatNumber:true}; }
const native={component:NativeInteger,supportedTypes:['integer'],extractProps:()=>({formatNumber:true})};
const modules={
 '@odoo/owl':{Component:class{constructor(props){this.props=props;}},useState:state=>state},
 '@web/core/registry':{registry:{category:()=>({add:(key,value)=>entries.set(key,value)})}},
 '@web/views/fields/integer/integer_field':{IntegerField:NativeInteger,integerField:native},
};
const module=new SourceTextModule(await readFile(new URL('../../static/src/js/garment_quantity.js',import.meta.url),'utf8'));
await module.link(path=>new SyntheticModule(Object.keys(modules[path]),function(){for(const [key,value] of Object.entries(modules[path]))this.setExport(key,value);}));
await module.evaluate();
function field(quantity=1,readonly=false){const updates=[];const record={data:{quantity},update:async values=>{updates.push(values);Object.assign(record.data,values);}};const result=new module.namespace.GarmentQuantity({name:'quantity',record,readonly});result.setup();return{result,updates,record};}

test('Quantity choices 1–10 call the existing record update and retain native integer parsing',async()=>{
 const {result,updates}=field();assert.deepEqual(result.choices,[1,2,3,4,5,6,7,8,9,10]);assert.equal(result.selection,'1');
 await result.select({target:{value:'5'}});assert.deepEqual(updates,[{quantity:5}]);assert.equal(result.selection,'5');
 assert.equal(entries.get('tailoring_garment_quantity').extractProps,native.extractProps);
 assert.equal(module.namespace.GarmentQuantity.components.IntegerField,NativeInteger);
});
test('Custom keeps the current quantity and preserves saved quantities above ten',async()=>{
 const {result,updates,record}=field();await result.select({target:{value:'custom'}});assert.equal(result.isCustom,true);assert.equal(updates.length,0);
 await record.update({quantity:12});assert.equal(result.quantity,12);assert.equal(result.selection,'custom');
 assert.equal(field(12).result.selection,'custom');
 await result.select({target:{value:'3'}});assert.equal(result.selection,'3');
});
test('Readonly delivered quantities cannot change and invalid menu values are ignored',async()=>{
 const locked=field(2,true);await locked.result.select({target:{value:'10'}});assert.equal(locked.updates.length,0);
 const editable=field();await editable.result.select({target:{value:'0'}});await editable.result.select({target:{value:'garbage'}});assert.equal(editable.updates.length,0);
});
