import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {SourceTextModule,SyntheticModule} from 'node:vm';
const services={};
const modules={
 '@odoo/owl':{Component:class{},useState:x=>x,onWillStart:()=>{},useEffect:()=>{}},
 '@web/core/utils/hooks':{useService:n=>services[n]},
 '@web/core/l10n/translation':{_t:x=>x},
 '@web/views/fields/formatters':{formatFloat:x=>String(x)},
 '@web/core/registry':{registry:{category:()=>({add(){}})}},
 '@web/views/widgets/standard_widget_props':{standardWidgetProps:{}},
};
const mod=new SourceTextModule(await readFile(new URL('../../static/src/js/receive_payment.js',import.meta.url),'utf8'));
await mod.link(n=>new SyntheticModule(Object.keys(modules[n]),function(){for(const[k,v]of Object.entries(modules[n]))this.setExport(k,v);}));await mod.evaluate();
function widget(){const c=new mod.namespace.ReceivePayment();c.props={record:{resId:42,isDirty:false,data:{},load:async()=>{}}};c.setup();return c;}
test('Completed input registers once, reloads confirmed totals and clears amount',async()=>{
 let release,calls=0,loads=0;
 services.orm={call:async(model,method,args)=>{calls++;assert.equal(model,'tailoring.order');assert.equal(method,'action_auto_receive_payment');assert.deepEqual(args.slice(0,2),[[42],500]);assert.match(args[2],/^[0-9a-f-]{36}$/);await new Promise(r=>release=r);return {payment_ids:[1]};}};
 services.notification={add:()=>{}};
 const c=widget();c.props.record.load=async()=>loads++;
 c.onInput({target:{value:'500'}});assert.equal(calls,0);
 const first=c.receive();await c.receive();assert.equal(calls,1);release();await first;
 assert.equal(loads,1);assert.equal(c.state.amount,'');assert.equal(c.token,null);
});
test('Failed/uncertain requests retain the amount and retry the same token',async()=>{
 const tokens=[];let calls=0;
 services.orm={call:async(_m,_f,args)=>{tokens.push(args[2]);if(!calls++)throw new Error('Connection lost');return {payment_ids:[1]};}};
 services.notification={add:()=>{}};
 const c=widget();c.state.amount='500';await c.receive();assert.equal(c.state.amount,'500');assert.match(c.state.error,/Connection lost/);
 await c.receive();assert.equal(tokens[0],tokens[1]);assert.equal(c.state.amount,'');
});
test('Blank and zero entries do nothing; invalid values never call accounting',async()=>{
 services.orm={call:()=>assert.fail('Invalid receipt reached server')};services.notification={add:()=>{}};
 const c=widget();
 for(const value of ['', '0', '-1', 'NaN']){c.state.amount=value;await c.receive();}
 assert.match(c.state.error,/positive/);
});

test('Initial advance uses the same receipt API and clears only its own draft',async()=>{
 services.orm={call:async(_model,method,args)=>{assert.equal(method,'action_auto_receive_payment');assert.equal(args[1],1000);assert.equal(args[3],true);return {payment_ids:[1]};}};
 services.notification={add:()=>{}};
 const c=widget();assert.equal(c.canEnterAdvance,true);
 c.onAdvanceInput({target:{value:'1000'}});await c.receiveAdvance();
 assert.equal(c.state.advanceAmount,'');
 c.props.record.data.advance_payment=1000;assert.equal(c.canEnterAdvance,false);
});
