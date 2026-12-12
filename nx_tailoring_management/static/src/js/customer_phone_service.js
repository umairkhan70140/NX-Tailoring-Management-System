/** @odoo-module **/
import { registry } from '@web/core/registry';
import { phoneLookupKey } from './phone_format_utils';
registry.category('services').add('tailoring_phone', {start() { return {identity: async value => phoneLookupKey(value)}; }});
