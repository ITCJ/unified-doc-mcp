// WPS JS add-in host. Adapted from lc2panda/wps-skills (MIT).
function wpsQuery(app, request) {
    'use strict';
    function item(collection, index) {
        return collection.Item ? collection.Item(index) : collection(index);
    }
    function span(range) {
        return {start: range.Start, end: range.End, text: range.Text || ''};
    }
    function documents() {
        const result = [];
        for (let i = 1; i <= app.Documents.Count; i++) {
            const d = item(app.Documents, i);
            result.push({name: d.Name, path: d.FullName});
        }
        return result;
    }
    if (request.op === 'documents') return {documents: documents()};
    const d = app.ActiveDocument;
    if (!d) throw Error('No active WPS document');
    return desktopQuery({
        documents, name: d.Name, activePath: () => app.ActiveDocument.FullName,
        document: () => ({
            paragraphs: d.Paragraphs.Count, end: d.Content.End, saved: d.Saved,
            readOnly: d.ReadOnly, comments: d.Comments.Count, revisions: d.Revisions.Count,
            tracking: () => d.TrackRevisions,
            setTracking(value) { d.TrackRevisions = value; },
            selection: () => span(app.Selection.Range),
            read: (a,b) => d.Range(a,b).Text || '',
            paragraph: i => span(item(d.Paragraphs, i).Range),
            level(i) {
                const n = item(d.Paragraphs, i).OutlineLevel;
                return n >= 1 && n <= 9 ? n : null;
            },
            comment(index) {
                const c = item(d.Comments, index);
                return {index, author: c.Author, body: c.Range.Text, scope: span(c.Scope)};
            },
            revision(index) {
                const r = item(d.Revisions, index);
                return {index, author: r.Author, type: r.Type, ...span(r.Range)};
            },
            plain(a,b) {
                const r = d.Range(a,b);
                return [r.Fields, r.InlineShapes, r.OMaths, r.Hyperlinks, r.Revisions]
                    .every(x => x && x.Count === 0);
            },
            replace(a,b,text) { d.Range(a,b).Text = text; }
        })
    }, request);
}
