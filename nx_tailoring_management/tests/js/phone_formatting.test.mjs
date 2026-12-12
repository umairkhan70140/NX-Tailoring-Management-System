import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {SourceTextModule,SyntheticModule} from 'node:vm';
import * as utils from '../../static/src/js/phone_format_utils.js';
test('Pakistani mobile validation and dash insertion',()=>{
 assert.equal(utils.formatPakistaniDraft('0300'),'0300');
 assert.equal(utils.formatPakistaniDraft('03001'),'0300-1');
 assert.equal(utils.formatPakistaniDraft('0300123456789'),'0300-1234567');
 assert.equal(utils.parsePakistaniPhone('03001234567').number,'0300-1234567');
 for(const text of ['123','04001234567','+923001234567'])assert.throws(()=>utils.parsePakistaniPhone(text));
});
let starts=[],effects=[];
const config={default_country:'PK',countries:[]};
const values={
 '@odoo/owl':{Component:class{},useState:x=>x,useRef:()=>({}),onWillStart:f=>starts.push(f),onWillUnmount:()=>{},useEffect:f=>effects.push(f)},
 '@web/core/registry':{registry:{category:()=>({add(){}})}},
 '@web/core/utils/hooks':{useService:()=>({configuration:async()=>config}),useBus:()=>{}},
 '@web/core/l10n/translation':{_t:x=>x},
 '@web/views/fields/standard_field_props':{standardFieldProps:{}},
 './phone_format_utils':utils,
};
const source=await readFile(new URL('../../static/src/js/customer_phone_field.js',import.meta.url),'utf8');
const module=new SourceTextModule(source);
await module.link(n=>new SyntheticModule(Object.keys(values[n]),function(){for(const[k,v]of Object.entries(values[n]))this.setExport(k,v);}));
await module.evaluate();
async function field(update){
 starts=[];effects=[];const c=new module.namespace.CustomerPhoneField();
 c.props={name:'customer_phone',record:{data:{customer_phone:'',phone_country_code:'PK'},fields:{phone_country_code:{}},model:{bus:{trigger(){}}},resetFieldValidity(){},setInvalidField(){this.invalid=true;},update}};
 c.setup();return c;
}
test('Every keystroke stays visible without an ORM update or cursor replacement',async()=>{
 let writes=0;const c=await field(async()=>writes++);c.onFocus();
 for(const number of ['03001234567','03219876543'])for(let i=1;i<=number.length;i++){
  const text=number.slice(0,i);c.onInput({target:{value:text,selectionStart:text.length,setSelectionRange(){}}});effects[0]();assert.equal(c.state.text,utils.formatPakistaniDraft(text));
 }
 assert.equal(writes,0);
});
test('A delayed onchange cannot overwrite newer input; commits serialize',async()=>{
 let release;const saved=[];const c=await field(async value=>{saved.push(value);if(saved.length===1)await new Promise(r=>release=r);});
 c.onInput({target:{value:'03001234567',selectionStart:11,setSelectionRange(){}}});const first=c.onBlur();
 c.onFocus();c.onInput({target:{value:'03219876543',selectionStart:11,setSelectionRange(){}}});effects[0]();
 assert.equal(c.state.text,'0321-9876543');const second=c.onBlur();release();await Promise.all([first,second]);
 assert.deepEqual(saved.map(v=>v.customer_phone),['0300-1234567','0321-9876543']);
 assert.equal(c.state.text,'0321-9876543');assert.equal(c.state.dirty,false);
});
