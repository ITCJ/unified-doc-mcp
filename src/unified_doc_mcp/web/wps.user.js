// ==UserScript==
// @name         Unified Doc MCP · WPS
// @namespace    local.wps-web-live
// @version      3.0.0
// @homepageURL  https://github.com/ITCJ/unified-doc-mcp
// @supportURL   https://github.com/ITCJ/unified-doc-mcp/issues
// @description  按文件授权连接本机 MCP，支持多文档查询、批注与修订，写操作默认预览
// @match        https://weboffice.feishu-3rd-party-services.com/office/w/*
// @grant        GM_getValue
// @grant        GM_setValue
// @grant        GM_registerMenuCommand
// @grant        unsafeWindow
// @grant        GM_xmlhttpRequest
// @connect      127.0.0.1
// @run-at       document-end
// ==/UserScript==

(async function () {
    'use strict';
    const path = location.pathname;
    const id = /^\/office\/w\/([A-Za-z0-9_-]{8,128})\/?$/.exec(path)?.[1];
    if (!id) return;
    const setting = 'allow:' + id;
    const allowed = () => GM_getValue(setting, false) === true;
    const current = () => location.pathname === path && allowed();
    const port = GM_getValue('bridgePort', 18743);
    if (!Number.isInteger(port) || port < 1 || port > 65535) return;
    const storage = 'browserToken:' + port;
    let key = '', browser = '', title = '', notice;
    GM_registerMenuCommand('本机桥接端口 · ' + port, () => {
        const value = Number(prompt('本机桥接端口，保存后请刷新页面', String(port)));
        if (Number.isInteger(value) && value > 0 && value <= 65535)
            GM_setValue('bridgePort', value);
    });
    GM_registerMenuCommand('切换当前文档连接 · ' + id.slice(-6), () => {
        if (location.pathname !== path) return;
        GM_setValue(setting, !allowed());
        if (allowed()) panel?.remove();
        else notice?.remove();
    });
    function showPairing(text) {
        if (!notice) {
            notice = document.createElement('div');
            notice.style.cssText = 'position:fixed;bottom:36px;right:18px;z-index:2147483647;background:white;color:#222;border:1px solid #ddd;border-radius:12px;padding:14px;box-shadow:0 4px 20px #0002;font:14px/1.6 system-ui;white-space:pre-wrap;user-select:text';
        }
        notice.textContent = text;
        if (!notice.isConnected) document.body.append(notice);
    }
    function browserToken() {
        let token = GM_getValue(storage, '');
        if (!/^[0-9a-f]{64}$/.test(token)) {
            token = Array.from(crypto.getRandomValues(new Uint8Array(32)),
                b => b.toString(16).padStart(2, '0')).join('');
            GM_setValue(storage, token);
        }
        return token;
    }
    let panel;
    if (!allowed()) {
        panel = document.createElement('div');
        panel.style.cssText = 'position:fixed;bottom:36px;right:18px;z-index:2147483647';
        const box = panel.attachShadow({mode:'closed'});
        const card = document.createElement('div');
        card.style.cssText = 'background:white;color:#222;border:1px solid #ddd;border-radius:12px;padding:14px;box-shadow:0 4px 20px #0002;font:14px/1.6 system-ui;max-width:300px';
        card.textContent = '允许本机 Unified Doc MCP 读取和编辑此文档？（…' + id.slice(-6) + '）';
        card.append(document.createElement('br'));
        for (const [label, grant] of [['允许连接', true], ['暂不连接', false]]) {
            const button = document.createElement('button');
            button.textContent = label;
            button.style.cssText = 'cursor:pointer;margin:10px 10px 0 0;padding:6px 12px;border-radius:6px;border:0;background:' + (grant ? '#2563eb;color:white' : '#eee;color:#222');
            button.addEventListener('click', event => {
                if (!event.isTrusted || location.pathname !== path) return;
                GM_setValue(setting, grant);
                panel.remove();
            });
            card.append(button);
        }
        box.append(card);
        document.body.append(panel);
    }
    const sleep = ms => new Promise(resolve => setTimeout(resolve, ms));
    function post(path, data, secret = key) {
        const headers = {'Content-Type': 'application/json', 'X-WPS-Key': secret, 'X-WPS-Mode': 'paired'};
        if (path !== 'enroll') {
            headers['X-WPS-Document'] = id;
            headers['X-WPS-Browser'] = browser;
        }
        return new Promise((resolve, reject) => GM_xmlhttpRequest({
            method: 'POST',
            url: 'http://127.0.0.1:' + port + '/' + path,
            headers,
            redirect: 'error',
            anonymous: true,
            timeout: 12000,
            data: JSON.stringify(data),
            onload(response) {
                try {
                    if (response.status !== 200) throw Object.assign(Error('HTTP ' + response.status), {status: response.status});
                    resolve(JSON.parse(response.responseText));
                } catch (e) { reject(e); }
            },
            onerror: reject,
            ontimeout: reject
        }));
    }
    // Embedded objects can occupy different lengths in Range and plain text.
    async function locate(doc, offset, term, end) {
        let start = Math.min(offset, end);
        for (let attempt = 0; attempt < 6; attempt++) {
            const length = start ? (await doc.Range(0, start).Text).length : 0;
            if (length === offset) {
                const stop = start + term.length;
                if (stop <= end && await doc.Range(start, stop).Text === term)
                    return {start, end: stop, verified: true};
                break;
            }
            start += offset - length;
            if (start < 0 || start > end) break;
        }
        return {textOffset: offset, verified: false};
    }
    async function paragraphs(doc, op, args) {
        const collection = doc.Content.Paragraphs;
        const count = await collection.Count;
        const headings = op === 'headings';
        const first = headings ? 1 : Number(args[0]);
        const last = headings ? count : Number(args[1] ?? first);
        const level = headings && args.length ? Number(args[0]) : undefined;
        if (![first, last].every(Number.isInteger) || first < 1 || last < first || last > count ||
            (!headings && last - first >= 20)) throw Error('Expected paragraph numbers 1..' + count + ', up to 20 at once');
        if (level !== undefined && (!Number.isInteger(level) || level < 1 || level > 9))
            throw Error('Expected heading level 1..9');
        const rows = [];
        async function readOne(index) {
            const range = collection.Item(index).Range;
            const outline = await range.ParagraphFormat.OutlineLevel;
            if (headings && (!(outline >= 1 && outline <= 9) || (level && outline !== level))) return;
            const [start, end, text] = await Promise.all([range.Start, range.End, range.Text]);
            return {index, level: outline ?? null, start, end, text: text.replace(/\r$/, '')};
        }
        for (let i = first; i <= last; i += 8) {
            const batch = Array.from({length: Math.min(8, last-i+1)}, (_, j) => readOne(i+j));
            rows.push(...(await Promise.all(batch)).filter(Boolean));
        }
        return {count: rows.length, rows};
    }
    function integer(value, min, max) {
        const n = Number(value);
        if (!Number.isSafeInteger(n) || n < min || n > max)
            throw Error('Expected integer ' + min + '..' + max);
        return n;
    }

    async function checkedRange(doc, args) {
        const start = integer(args[0], 0, await doc.Content.End);
        const expected = args[1];
        if (!expected || expected.length > 8000 || /[\x00-\x08\r\n]/.test(expected))
            throw Error('Expected nonempty plain text within one paragraph');
        const end = start + expected.length;
        if (end > await doc.Content.End || await doc.Range(start, end).Text !== expected)
            throw Error('Original text mismatch. Search again.');
        return {start, end};
    }

    async function formulas(doc, args) {
        const collection = doc.Content.Paragraphs;
        const count = await collection.Count;
        const rows = [];
        for (let i = 1; i <= count; i += 8) {
            const batch = Array.from({length: Math.min(8, count-i+1)}, async (_, j) => {
                const range = collection.Item(i+j).Range;
                const text = (await range.Text).trim();
                const match = text.match(/^(.*?)\s*[（(](\d+)[)）]$/u);
                if (!match || !/[=≈≠≤≥∑∏∈→]/u.test(match[1])) return;
                if (args.length && match[2] !== args[0]) return;
                return {number: match[2], paragraph: i+j, start: await range.Start,
                        end: await range.End, text: match[1].trim()};
            });
            rows.push(...(await Promise.all(batch)).filter(Boolean));
        }
        return {format: 'numbered linear text', rows};
    }

    async function tableData(doc, args) {
        const index = integer(args[0], 1, await doc.Tables.Count);
        const table = doc.Tables.Item(index);
        const rows = await table.Rows.Count;
        const first = integer(args[1] ?? 1, 1, rows);
        const last = integer(args[2] ?? Math.min(rows, first+19), first, Math.min(rows, first+19));
        const values = [];
        for (let i = first; i <= last; i++) {
            const cells = table.Rows.Item(i).Cells;
            const count = integer(await cells.Count, 1, 1024);
            const row = [];
            for (let j = 1; j <= count; j++)
                row.push((await cells.Item(j).Range.Text).replace(/\r\x07?$/, ''));
            values.push(row);
        }
        return {index, rows, first, last, values};
    }

    async function revision(doc, index) {
        const item = doc.Revisions.Item(index);
        const range = item.Range;
        return {index, author: await item.Author, date: await item.Date, type: await item.Type,
                start: await range.Start, end: await range.End, text: await range.Text};
    }

    async function mutation(doc, job) {
        const {op, args} = job;
        const apply = job.apply === true;
        if (apply && !(Date.now() < job.expires)) throw Error('Expired write request');
        const preview = {preview: true, op, args};
        if (op === 'tracking') {
            if (!['on', 'off'].includes(args[0])) throw Error('Expected on or off');
            const before = await doc.TrackRevisions;
            if (!apply) return {...preview, before};
            doc.TrackRevisions = args[0] === 'on';
            const tracking = await doc.TrackRevisions;
            if (tracking !== (args[0] === 'on')) throw Error('Tracking state not confirmed');
            return {tracking};
        }
        if (op === 'accept' || op === 'reject') {
            const index = integer(args[0], 1, await doc.Revisions.Count);
            const current = await revision(doc, index);
            if (!apply) return {...preview, current};
            if (!args[1] || JSON.stringify(JSON.parse(args[1])) !== JSON.stringify(current))
                throw Error('Pass the unchanged revision object from the preview');
            const item = doc.Revisions.Item(index);
            if (op === 'accept') await item.Accept();
            else await item.Reject();
            return {op, index, remaining: await doc.Revisions.Count};
        }
        if (op === 'insert-after') {
            const {end} = await checkedRange(doc, args);
            const text = args[2];
            if (!text?.trim() || text.length > 8000 || /[\x00-\x08\r\n]/.test(text))
                throw Error('Expected single-line text');
            const tracking = await doc.TrackRevisions;
            if (!apply) return {...preview, tracking, position: end};
            if (tracking !== true) throw Error('Enable tracking before insertion');
            const range = await doc.Range(end, end);
            if (await range.Start !== end || await range.End !== end ||
                (end + text.length <= job.originalEnd && await doc.Range(end, end + text.length).Text === text))
                throw Error('Invalid insertion point or duplicate text');
            await checkedRange(doc, args);
            range.Text = text;
            return {op, start: end, verified: await doc.Range(end, end + text.length).Text === text};
        }
        if (op === 'replace' || op === 'comment-add') {
            const {start, end} = await checkedRange(doc, args);
            const text = args[2];
            if (typeof text !== 'string' || text.length > 8000 || /[\x00-\x08\r\n]/.test(text))
                throw Error('Expected plain replacement or comment');
            if (op === 'comment-add') {
                if (!text.trim()) throw Error('Empty comment');
                if (!apply) return preview;
                await doc.Comments.Add({Range: {Start: start, End: end}, Text: text});
                return {op, hasComments: await doc.HasComments()};
            }
            const tracking = await doc.TrackRevisions;
            if (!apply) return {...preview, tracking};
            if (tracking !== !job.plain) throw Error('Tracking mode differs from requested mode');
            const range = await doc.Range(start, end);
            if (await range.Text !== args[1]) throw Error('Range changed');
            if (await doc.TrackRevisions !== tracking) throw Error('Tracking changed');
            range.Text = text;
            const actual = await doc.Range(start, start + text.length).Text;
            const newEnd = await doc.Content.End;
            return {op, start, tracking, verified: actual === text &&
                newEnd === job.originalEnd + text.length - args[1].length};
        }
        const CommentId = args[0];
        if (!CommentId) throw Error('Missing comment ID');
        const reference = await doc.Comments.GetCommentReferenceText({CommentId});
        if (op === 'comment-ref') return {CommentId, reference};
        const Text = args[1];
        if (op !== 'comment-delete' && !Text?.trim()) throw Error('Empty comment');
        if (!apply) return {...preview, reference};
        if (op === 'comment-reply') await doc.Comments.ReplyComment({CommentId, Text});
        else if (op === 'comment-edit') await doc.Comments.ModifyComment({CommentId, Text});
        else if (op === 'comment-delete') await doc.Comments.DeleteCommentById({CommentId});
        else throw Error('Unknown comment operation');
        return {op, CommentId};
    }
    async function query(job) {
        const {op, args} = job;
        const doc = unsafeWindow.WPSOpenApi?.Application?.ActiveDocument;
        if (!doc) return {error: 'WPSOpenApi not ready'};
        const end = await doc.Content.End;
        switch (op) {
            case 'objects':
                return {inline: await doc.InlineShapes.Count, floating: await doc.Shapes.Count,
                        tables: await doc.Tables.Count, tracking: await doc.TrackRevisions,
                        revisions: await doc.Revisions.Count, comments: await doc.HasComments()};
            case 'image': {
                if (!['inline','floating'].includes(args[0])) throw Error('Expected inline or floating');
                const collection = args[0] === 'inline' ? doc.InlineShapes : doc.Shapes;
                const index = integer(args[1], 1, await collection.Count);
                const image = await collection.Item(index).OriginData;
                if (typeof image !== 'string' || !image.startsWith('data:image/'))
                    throw Error('No original image available for this object');
                return {image};
            }
            case 'table': return tableData(doc, args);
            case 'formulas': return formulas(doc, args);
            case 'revisions': {
                const count = await doc.Revisions.Count;
                const offset = integer(args[0] ?? 0, 0, count);
                const limit = integer(args[1] ?? 10, 1, 50);
                const items = [];
                for (let i = offset+1; i <= Math.min(count, offset+limit); i++)
                    items.push(await revision(doc, i));
                return {tracking: await doc.TrackRevisions, count, items};
            }
            case 'insert-after': case 'replace': case 'tracking': case 'accept': case 'reject':
            case 'comment-add': case 'comment-edit': case 'comment-delete':
            case 'comment-reply': case 'comment-ref':
                return mutation(doc, {...job, originalEnd: end});

            case 'headings':
            case 'paragraph':
                return paragraphs(doc, op, args);
            case 'info':
                return {end, paragraphs: await doc.Content.Paragraphs.Count, hidden: document.hidden};
            case 'selection': {
                const range = doc.ActiveWindow.Selection.Range;
                return {start: await range.Start, end: await range.End, text: await range.Text};
            }
            case 'read': {
                const [a, b] = args.map(Number);
                if (!Number.isSafeInteger(a) || !Number.isSafeInteger(b) || a < 0 || b < a || b > end || b-a > 8000)
                    return {error: 'Expected start and end, maximum 8000 characters'};
                return {text: await doc.Range(a, b).Text};
            }
            case 'search': {
                const term = args[0];
                if (!term) return {error: 'Missing literal search term'};
                const text = await doc.Range(0, end).Text;
                const hits = [];
                for (let i = text.indexOf(term); i >= 0 && hits.length < 20; i = text.indexOf(term, i + term.length)) {
                    hits.push(await locate(doc, i, term, end));
                }
                return {hits};
            }
            case 'comments': {
                const offset = Number(args[0] ?? 0);
                const limit = Number(args[1] ?? 10);
                if (!Number.isSafeInteger(offset) || offset < 0 || !Number.isInteger(limit) || limit < 1 || limit > 50)
                    return {error: 'Expected nonnegative offset and limit 1..50'};
                const hasComments = await doc.HasComments();
                const items = await doc.GetComments({Offset: offset, Limit: limit});
                for (const item of items) {
                    if (item.commentId == null) continue;
                    try {
                        item.reference = await doc.Comments.GetCommentReferenceText({CommentId: item.commentId});
                    } catch { item.referenceUnavailable = true; }
                }
                return {hasComments, offset, limit, count: items.length, items};
            }
            default: return {error: 'Unknown operation'};
        }
    }
    // During streaming layout the SDK can report only the first few pages.
    async function awaitLayout() {
        let previous;
        let stable = 0;
        for (let attempt = 0; attempt < 40; attempt++) {
            try {
                const doc = unsafeWindow.WPSOpenApi?.Application?.ActiveDocument;
                if (doc) {
                    const count = await doc.Content.Paragraphs.Count;
                    if (count) {
                        const last = await doc.Content.Paragraphs.Item(count).Range.End;
                        const signature = [count, last, await doc.Content.End, await doc.InlineShapes.Count,
                                           await doc.Tables.Count].join('/');
                        stable = signature === previous ? stable + 1 : 0;
                        previous = signature;
                        if (stable >= 3 && performance.now() > 18000) return;
                    }
                }
            } catch { stable = 0; }
            await sleep(1000);
        }
        throw Error('Document layout is still changing');
    }
    let ready = false;
    let connected = false;
    while (location.pathname === path) {
        try {
            if (!current()) {
                ready = false;
                await sleep(1000);
                continue;
            }
            if (!connected) {
                const token = browserToken();
                const pairing = await post('enroll', {}, token);
                if (!current()) continue;
                if (!pairing.paired) {
                    if (!/^[0-9A-F]{10}$/.test(pairing.code)) throw Error('Invalid response');
                    showPairing('首次连接 · 在本机终端确认配对（5 分钟内）\n' +
                        'wps-web-bridge approve ' + pairing.code);
                    await sleep(2500);
                    continue;
                }
                notice?.remove();
                browser = pairing.browser;
                const response = await post('connect', {}, token);
                if (!response.key) throw Error('Missing document key');
                key = response.key;
                connected = true;
            }
            if (!ready) {
                await awaitLayout();
                ready = true;
            }
            if (!current()) continue;
            if (!title) {
                try {
                    const name = await unsafeWindow.WPSOpenApi.Application.ActiveDocument.Name;
                    if (typeof name === 'string') title = name.slice(0, 240);
                } catch {}
                if (!title) title = document.title.slice(0, 240);
            }
            const job = await post('poll', {protocol: 3, title});
            if (!job.id) continue;
            let result;
            if (!current() || Date.now() > job.expires) {
                await post('result', {id: job.id, result: {error: 'Document changed, disconnected or request expired'}});
                continue;
            }
            try { result = await query(job); }
            catch (e) { result = {error: String(e).slice(0, 150)}; }
            await post('result', {id: job.id, result});
        } catch (error) {
            if (error?.status === 403) connected = false;
            if (!connected && current()) showPairing('无法连接本机桥接，请运行 wps-web-bridge status 并检查端口 ' + port);
            await sleep(3000);
        }
    }
})();
