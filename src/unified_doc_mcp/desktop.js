// Adapted from wps-skills and word-mcp-live (MIT). See THIRD_PARTY.md.
// Synchronous host objects. Load this file before word.js or wps.js.
function desktopQuery(host, request) {
    'use strict';
    function number(n, low, high) {
        if (!Number.isSafeInteger(n) || n < low || n > high)
            throw Error('Invalid index or range');
        return n;
    }
    if (request.op === 'documents') return {documents: host.documents()};
    const path = request.path;
    function checkTarget() {
        if (typeof path !== 'string' || path[0] !== '/' || host.activePath() !== path)
            throw Error('Active document changed or path is not local');
        if (host.documents().filter(d => d.name.normalize("NFC").toLowerCase() === host.name.normalize("NFC").toLowerCase()).length !== 1)
            throw Error('Ambiguous document name');
    }
    checkTarget();
    const doc = host.document();
    const count = doc.paragraphs;
    switch (request.op) {
        case 'info':
            return {path, paragraphs: count, tracking: doc.tracking(), saved: doc.saved,
                    readOnly: doc.readOnly, comments: doc.comments, revisions: doc.revisions};
        case 'selection': return doc.selection();
        case 'read': {
            const start = number(request.start, 0, doc.end);
            const end = number(request.end, start, Math.min(doc.end, start + 8000));
            return {start, end, text: doc.read(start, end)};
        }
        case 'paragraph':
        case 'headings': {
            const headings = request.op === 'headings';
            const first = headings ? 1 : number(request.start, 1, count);
            const last = headings ? count : number(request.end === undefined ? first : request.end,
                                                    first, Math.min(first + 19, count));
            const rows = [];
            for (let index = first; index <= last; index++) {
                const level = doc.level(index);
                if (headings && (!level || (request.level && request.level !== level))) continue;
                const span = doc.paragraph(index);
                span.text = span.text.replace(/[\r\x07]+$/, '');
                if (!headings || span.text.trim()) rows.push({index, level, ...span});
            }
            return {count: rows.length, rows};
        }
        case 'comments':
        case 'revisions': {
            const total = doc[request.op];
            const offset = number(request.offset === undefined ? 0 : request.offset, 0, total);
            const limit = number(request.limit === undefined ? 10 : request.limit, 1, 50);
            const items = [];
            for (let i = offset + 1; i <= Math.min(total, offset + limit); i++)
                items.push(request.op === 'comments' ? doc.comment(i) : doc.revision(i));
            return {count: total, items};
        }
        case 'search': {
            const term = request.text;
            if (typeof term !== 'string' || !term) throw Error('Expected search text');
            const hits = [];
            for (let i = 1; i <= count && hits.length < 20; i++) {
                const p = doc.paragraph(i);
                for (let pos = p.text.indexOf(term); pos >= 0 && hits.length < 20;
                     pos = p.text.indexOf(term, pos + term.length)) {
                    const start = p.start + pos;
                    const end = start + term.length;
                    if (end <= p.end && doc.read(start, end) === term)
                        hits.push({paragraph: i, start, end, verified: true});
                    else hits.push({paragraph: i, verified: false});
                }
            }
            return {hits};
        }
        case 'replace': {
            const {original, text} = request;
            if (typeof original !== 'string' || !original || typeof text !== 'string' ||
                original === text || /[\x00-\x1f]/.test(original + text))
                throw Error('Expected changed plain text within one paragraph');
            const start = number(request.start, 0, doc.end);
            const end = number(start + original.length, start, doc.end);
            function checkRange() {
                if (doc.readOnly || doc.read(start, end) !== original || !doc.plain(start, end))
                    throw Error('Read-only, stale text or protected range');
            }
            checkRange();
            const before = doc.tracking();
            if (request.apply !== true) return {preview: true, start, end, tracking: before};
            if (typeof before !== 'boolean') throw Error('Unknown tracking state');
            try {
                if (!before) doc.setTracking(true);
                checkTarget();
                checkRange();
                if (!doc.tracking()) throw Error('Tracking unavailable');
                doc.replace(start, end, text);
                return {start, verified: text ? doc.read(start, start + text.length) === text : null,
                        inspectRevisions: true};
            } finally {
                if (!before) {
                    doc.setTracking(false);
                    if (doc.tracking()) throw Error('Check tracking state before retrying');
                }
            }
        }
        default: throw Error('Unsupported desktop operation');
    }
}
