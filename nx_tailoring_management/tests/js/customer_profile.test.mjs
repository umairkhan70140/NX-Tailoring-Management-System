import { phoneLookupKey, parsePakistaniPhone } from '../../static/src/js/phone_format_utils.js';
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { SourceTextModule, SyntheticModule } from 'node:vm';
const calls=[],actions=[],dialogs=[],notifications=[];
let response=[{id:45}];
const services={tailoring_phone:{identity:async value=>phoneLookupKey(value)},
 ui:{isSmall:false},
 orm:{
   searchRead:async(...args)=>{calls.push(args);return response;},
   read:async(model,ids,fields)=>{calls.push(['read',model,ids,fields]);return [{id:ids[0],name:'Khan',tailoring_customer_id:'4567',phone:'0300-1234567',tailoring_department:'both',street:'Main Market',active:true}];},
   write:async(...args)=>{calls.push(['write',...args]);return true;},
 },
 action:{doAction:async a=>actions.push(a)},
 dialog:{add:(...args)=>dialogs.push(args)},
 notification:{add:(msg,opts)=>notifications.push({msg,opts})},
};
const values={
 '@odoo/owl':{Component:class{},useState:x=>x,onWillStart:fn=>{try{fn();}catch{}}},
 '@web/core/registry':{registry:{category:()=>({add(){}})}},
 '@web/core/utils/hooks':{useService:n=>services[n]},
 '@web/core/l10n/translation':{_t:(s,v)=>s.replace('%s',v)},
 '@web/core/l10n/dates':{formatDate:d=>String(d)},
 '@web/views/fields/standard_field_props':{standardFieldProps:{}},
 '@web/views/widgets/standard_widget_props':{standardWidgetProps:{}},
 '@web/views/view_dialogs/select_create_dialog':{SelectCreateDialog:class{}},
 '@web/views/form/form_controller':{FormController:class{get modelParams(){return{config:{mode:this.props.readonly?'readonly':'edit'}};}}},
 '@web/views/form/form_view':{formView:{}},
 '@web/views/list/list_controller':{ListController:class{static components={};}},
 '@web/views/list/list_view':{listView:{}},
 '@web/core/dialog/dialog':{Dialog:class{}},
};
async function load(path){const m=new SourceTextModule(await readFile(new URL(path,import.meta.url),'utf8'));await m.link(n=>new SyntheticModule(Object.keys(values[n]),function(){for(const [k,v]of Object.entries(values[n]))this.setExport(k,v);}));await m.evaluate();return m.namespace;}
const base=await load('../../static/src/js/customer_id_search.js');
values['./customer_id_search']={CustomerIdSearch:base.CustomerIdSearch};
values['./customer_phone_field']={PakistaniPhoneInput:class{}};
values['./phone_format_utils']={parsePakistaniPhone,formatCustomerPhone:x=>x,cleanCustomerPhoneDigits:x=>x,formatPakistaniPhone:x=>x,cleanPakistaniPhoneDigits:x=>x};
values['./pakistani_phone_utils']=values['./phone_format_utils'];
const mod=await load('../../static/src/js/customer_profile.js');
function search(code){const c=new mod.CustomerProfileSearch();c.setup();c.state.code=code;return c;}
test('Customer ID search opens the customer profile rather than any order',async()=>{
 response=[{id:45}];await search('0001').search();
 assert.equal(calls.at(-1)[0],'res.partner');
 assert.deepEqual(calls.at(-1)[1],[['is_tailoring_customer','=',true],['tailoring_customer_id','=','0001']]);
 assert.equal(actions.at(-1).res_model,'res.partner');assert.equal(actions.at(-1).res_id,45);
 assert.equal(actions.at(-1).context.form_view_ref,'nx_tailoring_management.view_tailoring_customer_form');
 assert.equal(calls.at(-1)[3].context.active_test,false);
});
test('Shared last-four IDs require a customer choice without merging or arbitrary selection',async()=>{
 response=[{id:45},{id:67}];const before=actions.length;await search('4567').search();
 assert.equal(actions.length,before);const props=dialogs.at(-1)[1];assert.equal(props.resModel,'res.partner');
 assert.equal(props.multiSelect,false);assert.equal(props.noCreate,true);
 await props.onSelected([67]);assert.equal(actions.at(-1).res_id,67);
});
test('No matches and invalid input remain clear and do not navigate',async()=>{
 response=[];const c=search('9999'),before=actions.length;await c.search();
 assert.equal(c.state.message,'No matching customers found.');assert.equal(actions.length,before);
 const invalid=search('12');const count=calls.length;await invalid.search();assert.equal(calls.length,count);
});
test('Customer name and full phone use saved customer configuration fields',async()=>{
 response=[{id:45}];await search('Ali Khan').search();assert.deepEqual(calls.at(-1)[1],[['is_tailoring_customer','=',true],['name','ilike','Ali Khan']]);
 await search('+92 300-1234567').search();assert.equal(calls.at(-1)[1].at(-1)[0],'tailoring_phone_key');assert.equal(calls.at(-1)[1].at(-1)[2],'923001234567');
});
test('Existing profiles start read-only; new customer forms remain editable',()=>{
 const c=new mod.CustomerProfileController();c.props={resId:45};assert.equal(c.modelParams.config.mode,'readonly');
 c.props={};assert.equal(c.modelParams.config.mode,'edit');
 const editor=new mod.CustomerEdit();let mode;editor.props={record:{switchMode:value=>mode=value}};editor.edit();assert.equal(mode,'edit');
});
test('Measurement cards use real immutable revision records and preserve review state',async()=>{
 const c=new mod.CustomerMeasurementCards();c.setup();
 const r={id:'virtual',resId:10,resModel:'tailoring.customer.measurement.profile',data:{garment_type_id:{display_name:'Coat'},gender:'gents',create_date:'2026-11-05',values_snapshot:[{value:38,selected:true}]}};
 c.props={record:{data:{profiles:{records:[r]}}},name:'profiles'};
 assert.equal(c.records[0],r);assert.equal(c.label(r),'Coat (Gents)');assert.equal(c.available(r),true);
 await c.open(r);assert.equal(actions.at(-1).res_id,10);assert.equal(actions.at(-1).res_model,r.resModel);
 r.data.values_snapshot[0].selected=false;assert.equal(c.available(r),false);
});
test('Customer address display removes empty lines without changing saved data',()=>{
 const c=new mod.CustomerAddress();const raw='Market Road\n\nLahore\n';c.props={record:{data:{address:raw}},name:'address'};
 assert.equal(c.text,'Market Road, Lahore');assert.equal(c.props.record.data.address,raw);
});
test('Back navigation requests the customer list without saving an empty new profile',async()=>{
 const c=new mod.CustomerBack();c.setup();c.props={record:{save(){throw new Error('Must not save');}}};
 services.orm.call=async(model,method)=>{assert.equal(model,'res.partner');assert.equal(method,'action_open_customer_list');return {res_model:'res.partner',views:[[false,'list'],[false,'form']]};};
 await c.back();assert.equal(actions.at(-1).views[0][1],'list');
});
test('Order number opens the original tailoring order through its checked action',async()=>{
 const c=new mod.CustomerOrderLink();c.setup();c.props={record:{resId:205}};
 services.orm.call=async(model,method,args)=>{assert.equal(model,'tailoring.order');assert.equal(method,'action_open_history_order');assert.deepEqual(args,[[205]]);return {res_model:model,res_id:205,views:[[false,'form']]};};
 await c.open();assert.equal(actions.at(-1).res_id,205);assert.equal(actions.at(-1).views[0][1],'form');
});
test('Customer list reuses profile search without globally replacing list controllers',()=>{
 assert.equal(mod.CustomerListController.components.CustomerProfileSearch,mod.CustomerProfileSearch);
 assert.equal(mod.CustomerListController.template,'nx_tailoring_management.CustomerListView');
 assert.equal(mod.CustomerProfileSearch.props.record.optional,true);
});
test('Header search uses the supported systray container rather than navbar menu entries',async()=>{
 const xml=await readFile(new URL('../../static/src/xml/customer_profile.xml',import.meta.url),'utf8');
 assert.match(xml,/t-portal="'.o_main_navbar .o_menu_systray'"/);
 assert.doesNotMatch(xml,/t-portal="'.o_main_navbar .o_menu_sections'"/);
});
test('Customer Edit opens CustomerEditDialog when record has resId',async()=>{
 const editor=new mod.CustomerEdit();
 editor.setup();
 editor.props={record:{resId:45,data:{name:'Khan',phone:'0300-1234567'}}};
 editor.edit();
 assert.equal(dialogs.at(-1)[0],mod.CustomerEditDialog);
 assert.equal(dialogs.at(-1)[1].record.resId,45);
});
test('CustomerCardEdit uses CustomerCardEdit template and opens dialog',async()=>{
 const cardEdit=new mod.CustomerCardEdit();
 cardEdit.setup();
 cardEdit.props={record:{resId:45,data:{name:'Khan',phone:'0300-1234567'}}};
 cardEdit.edit();
 assert.equal(mod.CustomerCardEdit.template,'nx_tailoring_management.CustomerCardEdit');
 assert.equal(dialogs.at(-1)[0],mod.CustomerEditDialog);
});
test('CustomerEditDialog validates required name and valid phone number',async()=>{
 let closed=false;
 const dialog=new mod.CustomerEditDialog();
 dialog.props={
  record:{resId:45,data:{name:'',phone:''}},
  close:()=>{closed=true;},
 };
 dialog.setup();
 dialog.state.name='';
 dialog.state.phone='0300-1234567';
 await dialog.save();
 assert.equal(dialog.state.error,'Customer Name is required.');
 assert.equal(closed,false);

 dialog.state.name='Khan';
 dialog.state.phone='';
 await dialog.save();
 assert.equal(dialog.state.error,'Phone Number is required.');
 assert.equal(closed,false);

 dialog.state.phone='1234'; // < 7 digits
 await dialog.save();
 assert.match(dialog.state.error,/Pakistani mobile number/);
 assert.equal(closed,false);
});
test('CustomerEditDialog computes customerIdPreview dynamically from phone',async()=>{
 const dialog=new mod.CustomerEditDialog();
 dialog.props={record:{resId:45,data:{name:'Khan',phone:'0300-1234567',tailoring_customer_id:'4567'}}};
 dialog.setup();
 assert.equal(dialog.customerIdPreview,'4567');
 dialog.state.phone='0312-9876543';
 assert.equal(dialog.customerIdPreview,'6543');
 dialog.setDepartment('gents');
 assert.equal(dialog.state.department,'gents');
 dialog.setDepartment('gents');
 assert.equal(dialog.state.department,false);
 dialog.setActive(false);
 assert.equal(dialog.state.active,false);
});
test('CustomerEditDialog saves changes to database and refreshes record',async()=>{
 let closed=false,reloaded=false;
 const dialog=new mod.CustomerEditDialog();
 dialog.props={
  record:{
   resId:45,
   data:{name:'Khan Old',phone:'0300-1111111',tailoring_customer_id:'1111',tailoring_department:'gents',street:'Old St',active:true},
   load:async()=>{reloaded=true;},
  },
  close:()=>{closed=true;},
 };
 dialog.setup();
 dialog.state.name='Khan Updated';
 dialog.state.phone='0300-9876543';
 dialog.state.department='ladies';
 dialog.state.street='New Address 123';
 dialog.state.active=true;

 await dialog.save();
 assert.equal(reloaded,true);
 assert.equal(closed,true);
 const lastWrite=calls.find(c=>c[0]==='write');
 assert.ok(lastWrite);
 assert.equal(lastWrite[1],'res.partner');
 assert.deepEqual(lastWrite[2],[45]);
 assert.equal(lastWrite[3].name,'Khan Updated');
 assert.equal(lastWrite[3].phone,'0300-9876543');
 assert.equal(lastWrite[3].tailoring_department,'ladies');
 assert.equal(lastWrite[3].street,'New Address 123');
 assert.equal(lastWrite[3].active,true);
});
