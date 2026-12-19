// Microsoft Word for Mac JXA. Adapted from ykarapazar/word-mcp-live (MIT).
function wordQuery(app, request) {
    'use strict';
    function span(range) {
        return {start: range.startOfContent(), end: range.endOfContent(), text: range.content() || ''};
    }
    function documents() {
        const result = [];
        for (let i = 0; i < app.documents.length; i++) {
            const d = app.documents[i];
            result.push({name: d.name(), path: d.posixFullName()});
        }
        return result;
    }
    if (request.op === 'documents') return {documents: documents()};
    if (!app.documents.length) throw Error('No open Word document');
    const active = app.activeDocument;
    const d = app.documents.byName(active.name());
    const range = (start, end) => d.createRange({start, end});
    return desktopQuery({
        documents, name: active.name(), activePath: () => app.activeDocument.posixFullName(),
        document: () => ({
            paragraphs: d.paragraphs.length, end: d.textObject.endOfContent(),
            saved: d.saved(), readOnly: d.readOnly(), comments: d.wordComments.length,
            revisions: d.revisions.length, tracking: () => d.trackRevisions(),
            setTracking(value) { d.trackRevisions = value; },
            selection: () => span(app.selection.textObject),
            read: (a,b) => range(a,b).content() || '',
            paragraph: i => span(d.paragraphs[i-1].textObject),
            level(i) {
                const label = String(d.paragraphs[i-1].paragraphFormat.outlineLevel());
                const match = label.match(/level\s*([1-9])$/i);
                return match ? Number(match[1]) : null;
            },
            comment(index) {
                const c = d.wordComments[index-1];
                return {index, author: c.author(), body: c.commentText.content(), scope: span(c.scope)};
            },
            revision(index) {
                const r = d.revisions[index-1];
                return {index, author: r.author(), type: r.revisionType(), ...span(r.textObject)};
            },
            plain(a,b) {
                const r = range(a,b);
                return [r.fields, r.inlineShapes, r.mathObjects, r.hyperlinkObjects, r.revisions]
                    .every(x => x.length === 0);
            },
            replace(a,b,text) { range(a,b).content = text; }
        })
    }, request);
}

function run(argv) {
    const app = Application('Microsoft Word');
    if (!app.running()) throw Error('Word is not running');
    return JSON.stringify(wordQuery(app, JSON.parse(argv[0])));
}
