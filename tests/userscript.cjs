// Exercise the distributed userscript without browser credentials.
const assert = require('node:assert/strict');
const vm = require('node:vm');
const fs = require('node:fs');
const path = require('node:path');
const source = fs.readFileSync(path.join(__dirname, '../src/unified_doc_mcp/web/wps.user.js'), 'utf8');
const grants = new Map();
async function open(id) {
    const buttons = [], posts = [], timers = [];
    let menu;
    const elem = () => ({
        style: {}, append() {}, attachShadow: elem, remove() {},
        addEventListener(name, fn) { buttons.push(fn); },
    });
    const ctx = {
        crypto: require('node:crypto').webcrypto,
        document: {body: elem(), createElement: elem, title: 'Example'},
        location: {pathname: '/office/w/' + id},
        GM_getValue: (k, fallback) => grants.get(k) ?? fallback,
        GM_setValue: (k, v) => grants.set(k, v),
        GM_registerMenuCommand: (_, f) => {menu = f;},
        GM_xmlhttpRequest: req => posts.push(req),
        setTimeout: fn => timers.push(fn),
    };
    vm.runInNewContext(source, ctx);
    const tick = async () => { timers.shift()?.(); await new Promise(resolve => setImmediate(resolve)); };
    return {buttons, posts, tick, ctx, toggle: () => menu()};
}
(async () => {
    const a = await open('exampleDoc1');
    assert.equal(a.posts.length, 0);
    a.buttons[0]({isTrusted: false});
    await a.tick();
    assert.equal(a.posts.length, 0);
    a.buttons[0]({isTrusted: true});
    await a.tick();
    assert.equal(a.posts[0].headers['X-WPS-Document'], undefined);
    assert.ok(a.posts[0].url.endsWith('/enroll'));
    const reply = (req, data) => req.onload({status:200,responseText:JSON.stringify(data)});
    reply(a.posts[0], {paired:false,code:'012345ABCD'});
    await a.tick();
    await a.tick();
    assert.equal(a.posts[1].headers['X-WPS-Key'], a.posts[0].headers['X-WPS-Key']);
    reply(a.posts[1], {paired:true,browser:'example'});
    await a.tick();
    assert.equal(a.posts[2].headers['X-WPS-Document'], 'exampleDoc1');
    assert.ok(a.posts[2].url.endsWith('/connect'));
    const b = await open('exampleDoc2');
    b.buttons[1]({isTrusted: true});
    await b.tick();
    assert.equal(b.posts.length, 0);
    const c = await open('exampleDoc1');
    assert.equal(c.posts.length, 1);
    c.toggle();
    assert.equal((await open('exampleDoc1')).posts.length, 0);
    const d = await open('exampleDoc3');
    d.ctx.location.pathname = '/office/w/exampleDoc4';
    d.buttons[0]({isTrusted: true});
    await d.tick();
    assert.equal(d.posts.length, 0);
    console.log('PASS userscript consent, isolation, persistence, revocation and navigation');
})().catch(err => { console.error(err); process.exitCode = 1; });
