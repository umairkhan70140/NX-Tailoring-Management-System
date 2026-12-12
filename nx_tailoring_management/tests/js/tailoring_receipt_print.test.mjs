import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { SourceTextModule, SyntheticModule, createContext } from 'node:vm';

async function setup() {
    const frames = [], closes = [], notices = [];
    const context = createContext({ setTimeout, clearTimeout, document: {
        createElement() {
            const listeners = {};
            const frame = { style: {}, prints: 0, removed: false,
                contentDocument: { body: { dataset: { tailoringReceiptReady: '1' } }, fonts: { ready: Promise.resolve() } },
                remove() { this.removed = true; },
                contentWindow: { focus() {}, addEventListener(name, fn) { listeners[name] = fn; },
                    print() { frame.prints++; } },
                finish() { listeners.afterprint(); },
            };
            frames.push(frame); return frame;
        },
        body: { appendChild() {} },
    } });
    const source = await readFile(new URL('../../static/src/js/tailoring_receipt_print.js', import.meta.url), 'utf8');
    const module = new SourceTextModule(source, { context });
    const imports = {
        '@web/core/registry': { registry: { category: () => ({ add() {} }) } },
        '@web/core/l10n/translation': { _t: message => message },
    };
    await module.link(name => new SyntheticModule(Object.keys(imports[name]), function () {
        for (const [key, value] of Object.entries(imports[name])) this.setExport(key, value);
    }, { context }));
    await module.evaluate();
    return { run: module.namespace.printTailoringReceipt, frames, closes, notices, env: { services: {
        action: { async doAction(action) { closes.push(action.type); } },
        notification: { add(message) { notices.push(message); } },
    } } };
}

for (const copy of ['tailor', 'customer', 'counter', 'all']) {
    test(`${copy}: one generated document, one print, close only after load; duplicate click shares operation`, async () => {
        const { run, frames, env, closes, notices } = await setup();
        const action = { params: { url: `/tailoring/print/${copy}/1`, close_after_print: true } };
        const first = run(env, action);
        assert.equal(run(env, action), first);
        assert.equal(frames.length, 1); assert.equal(closes.length, 0);
        await frames[0].onload();
        await frames[0].onload();
        assert.equal(frames[0].prints, 1);
        assert.deepEqual(closes, ['ir.actions.act_window_close']);
        frames[0].finish(); await first;
        assert.equal(frames[0].removed, true); assert.equal(notices.length, 0);
        const retry = run(env, action);
        assert.notEqual(retry, first);
        assert.equal(frames[1].src, action.params.url);
        await frames[1].onload();
        assert.equal(frames[1].prints, 1);
        frames[1].finish(); await retry;
    });
}

test('Access/render failures keep the wizard open and do not print an error page', async () => {
    const { run, frames, env, closes, notices } = await setup();
    const result = run(env, { params: { url: '/tailoring/print/tailor/2', close_after_print: true } });
    frames[0].contentDocument.body.dataset = {};
    await frames[0].onload(); await result;
    assert.equal(frames[0].prints, 0); assert.equal(closes.length, 0);
    assert.equal(notices.length, 1); assert.equal(frames[0].removed, true);
});

test('Printing directly from an order does not close the order', async () => {
    const { run, frames, env, closes } = await setup();
    const result = run(env, { params: { url: '/tailoring/print/tailor/3' } });
    await frames[0].onload(); frames[0].finish(); await result;
    assert.equal(closes.length, 0);
});
