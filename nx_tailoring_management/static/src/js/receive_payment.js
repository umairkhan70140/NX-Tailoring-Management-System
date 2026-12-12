/** @odoo-module **/
import {Component, onWillStart, useEffect, useState} from '@odoo/owl';
import {useService} from '@web/core/utils/hooks';
import {_t} from '@web/core/l10n/translation';
import {formatFloat} from '@web/views/fields/formatters';
import {registry} from '@web/core/registry';
import {standardWidgetProps} from '@web/views/widgets/standard_widget_props';
export function receiptToken() {
    const bytes = crypto.getRandomValues(new Uint8Array(16));
    bytes[6] = (bytes[6] & 15) | 64; bytes[8] = (bytes[8] & 63) | 128;
    const hex = Array.from(bytes, x => x.toString(16).padStart(2, '0')).join('');
    return [hex.slice(0,8),hex.slice(8,12),hex.slice(12,16),hex.slice(16,20),hex.slice(20)].join('-');
}
export class ReceivePayment extends Component {
    static template = 'nx_tailoring_management.ReceivePayment';
    static props = {...standardWidgetProps};
    setup() {
        this.state = useState({amount:'',advanceAmount:'',busy:false,error:'',currency:'',decimals:2});
        this.token = null;
        this.orm = useService('orm'); this.notification = useService('notification');
        onWillStart(() => this.loadCurrency());
        useEffect(() => {this.loadCurrency();}, () => [this.currencyId]);
    }
    get currencyId() {const c=this.props.record.data.currency_id;return typeof c==='number' ? c : c?.id || c?.[0];}
    async loadCurrency() {
        const id = this.currencyId;
        if(!id || this.loadedCurrency === id) return;
        this.loadedCurrency = id;
        const [currency] = await this.orm.read('res.currency',[id],['name','decimal_places']);
        if(this.currencyId === id) {this.state.currency=currency.name;this.state.decimals=currency.decimal_places;}
    }
    money(field) {return formatFloat(this.props.record.data[field] || 0,{digits:[16,this.state.decimals]});}
    get canEnterAdvance() {const data=this.props.record.data;return !data.advance_payment && !data.amount_paid && !['cancelled','delivered'].includes(data.state);}
    onAdvanceInput(event) {this.state.advanceAmount=event.target.value;this.state.error='';}
    receiveAdvance(event) {return this.receive(event,'advanceAmount');}
    onInput(event) {this.state.amount=event.target.value;this.state.error='';}
    onEnter(event) {if(event.key==='Enter'){event.preventDefault();event.target.blur();}}
    async receive(event, source='amount') {
        const text=this.state[source];
        if(this.state.busy || !text.trim() || Number(text)===0) return;
        if(this.token && this.tokenSource && this.tokenSource!==source) {this.state.error=_t('Retry the pending receipt in its original field first.');return;}
        const amount = Number(text);
        if(!Number.isFinite(amount) || amount <= 0) {this.state.error=source==='advanceAmount' ? _t('Enter a positive advance amount.') : _t('Enter a positive Amount Received Now.');return;}
        this.state.busy=true; this.state.error='';
        this.token ||= receiptToken();
        this.tokenSource=source;
        try {
            const record=this.props.record;
            if((!record.resId || record.isDirty) && !await record.save()) return;
            await this.orm.call('tailoring.order','action_auto_receive_payment',[[record.resId],amount,this.token,source==='advanceAmount']);
            // Never update paid amounts optimistically. Reload only after server success.
            await record.load();
            this.state[source]=''; this.token=null; this.tokenSource=null;
            this.notification.add(_t('Payment received successfully.'),{type:'success'});
        } catch(error) {
            // Retain both amount and token: a network retry must not charge twice.
            this.state.error=error.data?.message || error.message || _t('Payment failed. Your entered amount has been retained.');
            this.notification.add(this.state.error,{type:'danger'});
        } finally {this.state.busy=false;}
    }
}
registry.category('view_widgets').add('tailoring_receive_payment',{component:ReceivePayment});
