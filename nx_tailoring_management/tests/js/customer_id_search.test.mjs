import { phoneLookupKey, parsePakistaniPhone } from '../../static/src/js/phone_format_utils.js';
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { SourceTextModule, SyntheticModule } from 'node:vm';
const calls=[], actions=[], messages=[], registration=[], dialogs=[];
const services={tailoring_phone:{identity:async value=>phoneLookupKey(value)},orm:{searchRead:async(...args)=>{calls.push(args);return [{id:15}];}},
    action:{doAction:async action=>actions.push(action)},notification:{add:(...args)=>messages.push(args)},
    dialog:{add:(...args)=>dialogs.push(args)}};
const values={
    '@odoo/owl':{Component:class{},useState:x=>x},
    '@web/core/registry':{registry:{category:()=>({add:(...args)=>registration.push(args)})}},
    '@web/core/utils/hooks':{useService:name=>services[name]},
    '@web/core/l10n/translation':{_t:(text,value)=>text.replace('%s',value)},
    '@web/views/widgets/standard_widget_props':{standardWidgetProps:{}},
    '@web/views/view_dialogs/select_create_dialog':{SelectCreateDialog:class{}},
};
const module=new SourceTextModule(await readFile(new URL('../../static/src/js/customer_id_search.js',import.meta.url),'utf8'));
await module.link(name=>new SyntheticModule(Object.keys(values[name]),function(){for(const [k,v]of Object.entries(values[name]))this.setExport(k,v);}));
await module.evaluate();
function component(code){const c=new module.namespace.CustomerIdSearch();c.setup();c.state.code=code;return c;}

test('Search is a form widget rather than a global navbar item',()=>{
    assert.equal(registration[0][0],'tailoring_customer_search');
    assert.equal(registration[0][1].component,module.namespace.CustomerIdSearch);
});

test('Typing retains all four digits, ignores pasted spaces, and Enter submits',async()=>{
    const c=component('');
    for(const value of ['4','45','456','4567']){
        c.onInput({target:{value}});assert.equal(c.state.code,value);
    }
    c.onInput({target:{value:' 4567 '}});assert.equal(c.state.code,'4567');
    let prevented=false;await c.onKeydown({key:'Enter',preventDefault(){prevented=true;}});
    assert.equal(prevented,true);assert.deepEqual(actions.at(-1).domain,[['customer_id_code','=','4567']]);
});

test('Input does not truncate and cannot submit the surrounding order form',async()=>{
    const xml=await readFile(new URL('../../static/src/xml/customer_id_search.xml',import.meta.url),'utf8');
    assert.doesNotMatch(xml,/maxlength=|<form\b|type="submit"/);
    assert.match(xml,/t-on-keydown.stop="onKeydown"/);
    const view=await readFile(new URL('../../views/tailoring_order_views.xml',import.meta.url),'utf8');
    assert.match(view,/<widget name="tailoring_customer_search"/);
    assert.match(view,/\('name', 'ilike', self\), \('customer_name', 'ilike', self\), \('customer_id_code', '=', self\)/);
});

test('Invalid input produces inline feedback and no RPC',async()=>{
    for(const code of ['', '123','a']){
        const before=calls.length,c=component(code);await c.search();
        assert.equal(calls.length,before);assert.equal(c.state.message,'Enter a four-digit Customer ID, customer name, or phone number.');
    }
});

test('A unique match opens its existing form directly, preserving leading zeroes',async()=>{
    const c=component('0001');await c.search();
    const [model,domain,fields,options]=calls.at(-1);
    assert.equal(model,'tailoring.order');assert.deepEqual(domain,[['customer_id_code','=','0001']]);
    assert.deepEqual(fields,['id']);assert.equal(options.limit,2);
    assert.equal(options.context.active_test,false);assert.equal(options.context.hide_cancelled,false);
    const action=actions.at(-1);assert.deepEqual(action.domain,domain);
    assert.deepEqual(action.views,[[false,'form']]);
    assert.equal(action.res_id,15);assert.equal(action.limit,undefined);
    assert.equal(c.state.busy,false);
});

test('Duplicate IDs require a choice and open the chosen order in form view',async()=>{
    services.orm.searchRead=async()=>[{id:15},{id:26}];
    const before=actions.length,c=component('4567');await c.search();
    assert.equal(actions.length,before);
    const [,props]=dialogs.at(-1);
    assert.deepEqual(props.domain,[['customer_id_code','=','4567']]);
    assert.equal(props.noCreate,true);assert.equal(props.multiSelect,false);
    await props.onSelected([26]);
    assert.equal(actions.at(-1).res_id,26);
    assert.deepEqual(actions.at(-1).views,[[false,'form']]);
});

test('Customer names and normalized full phones are searchable without dropping name spaces',async()=>{
    services.orm.searchRead=async(...args)=>{calls.push(args);return [{id:15}];};
    const c=component('');c.onInput({target:{value:'Ali Khan'}});await c.search();
    assert.equal(c.state.code,'Ali Khan');
    assert.deepEqual(calls.at(-1)[1],['|',['customer_name','ilike','Ali Khan'],['partner_id.name','ilike','Ali Khan']]);
    c.onInput({target:{value:'0300-1234567'}});await c.search();
    assert.deepEqual(calls.at(-1)[1],['|',['customer_phone','ilike','0300-1234567'],['partner_id.tailoring_phone_key','=','923001234567']]);
});

test('No matches show a clear message without navigating',async()=>{
    services.orm.searchRead=async()=>[];
    const before=actions.length,c=component('9999');await c.search();
    assert.equal(c.state.message,'No matching orders found.');assert.equal(actions.length,before);
    assert.equal(c.state.busy,false);
});

test('In-flight searches cannot create duplicate requests and errors restore the control',async()=>{
    let release,count=0;services.orm.searchRead=()=>{count++;return new Promise(r=>{release=r;});};
    const c=component('4567'),pending=c.search();await c.search();assert.equal(count,1);
    release([]);await pending;assert.equal(c.state.busy,false);
    services.orm.searchRead=async()=>{throw new Error('RPC unavailable');};await c.search();
    assert.equal(c.state.busy,false);assert.equal(messages.at(-1)[1].type,'danger');
});
