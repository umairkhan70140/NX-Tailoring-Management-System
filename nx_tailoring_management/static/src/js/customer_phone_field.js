/** @odoo-module **/
import { Component, onWillUnmount, useEffect, useRef, useState } from '@odoo/owl';
import { registry } from '@web/core/registry';
import { _t } from '@web/core/l10n/translation';
import { useBus } from '@web/core/utils/hooks';
import { standardFieldProps } from '@web/views/fields/standard_field_props';
import { parsePakistaniPhone, formatCustomerPhone, cleanCustomerPhoneDigits, formatPakistaniDraft } from './phone_format_utils';

export { formatCustomerPhone, cleanCustomerPhoneDigits, formatPakistaniPhone, cleanPakistaniPhoneDigits } from './phone_format_utils';

export class PakistaniPhoneInput extends Component {
    static template = 'nx_tailoring_management.PakistaniPhoneInput';
    static props = {
        value: { type: [String, Boolean], optional: true },
        onChange: { type: Function, optional: true }, onDraft: { type: Function, optional: true },
        readonly: { type: Boolean, optional: true }, placeholder: { type: String, optional: true },
        id: { type: String, optional: true },
    };
    setup() {
        this.inputRef = useRef('input');
        this.state = useState({ text: formatCustomerPhone(this.storedValue), focused: false, dirty: false, pending: 0, error: '' });
        this.revision = 0;
        this.alive = true;
        this.pendingCommit = null;
        useEffect(() => {
            if (!this.state.focused && !this.state.dirty && !this.state.pending) this.reconcile();
        }, () => [this.storedValue, this.state.focused, this.state.dirty, this.state.pending]);
        if (this.props.record) {
            useBus(this.props.record.model.bus, 'NEED_LOCAL_CHANGES', event => event.detail.proms.push(this.commit()));
            useBus(this.props.record.model.bus, 'WILL_SAVE_URGENTLY', () => this.commit());
        }
        onWillUnmount(() => { this.alive = false; });
    }
    get storedValue() { return (this.props.record ? this.props.record.data[this.props.name] : this.props.value) || ''; }
    get formattedValue() { return formatCustomerPhone(this.storedValue); }
    get phoneHref() { try { return 'tel:' + parsePakistaniPhone(this.storedValue).number.replace('-', ''); } catch { return ''; } }
    reconcile() { this.state.text = formatCustomerPhone(this.storedValue); }
    onFocus() { this.state.focused = true; }
    onBlur() { this.state.focused = false; return this.commit(); }
    onInput(event) {
        const input = event.target;
        const before = input.value;
        const digitOffset = before.slice(0, input.selectionStart).replace(/[^0-9]/g, '').length;
        this.state.text = formatPakistaniDraft(before);
        input.value = this.state.text;
        const cursor = Math.min(this.state.text.length, digitOffset + (digitOffset > 4 ? 1 : 0));
        input.setSelectionRange(cursor, cursor);
        this.changed();
    }
    changed() {
        this.revision++;
        this.state.dirty = true;
        this.state.error = '';
        if (this.props.record) {
            this.props.record.resetFieldValidity(this.props.name);
            this.props.record.model.bus.trigger('FIELD_IS_DIRTY', true);
        }
        this.props.onDraft?.(this.state.text);
    }
    async commit() {
        if (!this.state.dirty) return this.pendingCommit?.promise;
        const revision = this.revision;
        let parsed;
        try {
            parsed = this.state.text.trim() ? parsePakistaniPhone(this.state.text) : { number: '', national: '' };
        } catch (error) {
            this.state.error = _t(error.message);
            this.props.record?.setInvalidField(this.props.name);
            return false;
        }
        if (this.pendingCommit?.revision === revision) return this.pendingCommit.promise;
        const previous = this.pendingCommit?.promise;
        this.state.pending++;
        const promise = (async () => {
            if (previous) await previous;
            if (this.props.record) {
                const values = { [this.props.name]: parsed.number };
                await this.props.record.update(values);
            } else await this.props.onChange?.(parsed.number);
            if (this.alive && revision === this.revision) {
                this.state.dirty = false;
                this.state.error = '';
                if (!this.state.focused) this.state.text = parsed.national;
                this.props.record?.model.bus.trigger('FIELD_IS_DIRTY', false);
            }
        })();
        this.pendingCommit = { revision, promise };
        try { await promise; }
        finally {
            this.state.pending--;
            if (this.pendingCommit?.promise === promise) this.pendingCommit = null;
        }
    }
}

export class CustomerPhoneField extends PakistaniPhoneInput {
    static props = { ...standardFieldProps, placeholder: { type: String, optional: true } };
}
export const customerPhoneField = {
    component: CustomerPhoneField, displayName: _t('Customer Phone'), supportedTypes: ['char'],
    extractProps: ({ placeholder }) => ({ placeholder }),
};
export const PakistaniPhoneField = CustomerPhoneField;
export const pakistaniPhoneField = customerPhoneField;
for (const name of ['customer_phone', 'pakistani_phone', 'nx_pakistani_phone']) registry.category('fields').add(name, customerPhoneField);
