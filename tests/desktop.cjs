const fs = require('node:fs');
const vm = require('node:vm');
const assert = require('node:assert/strict');
const path = require('node:path');
const context = vm.createContext({});
for (const file of ['desktop','word','wps'])
    vm.runInContext(fs.readFileSync(path.join(__dirname,'../src/unified_doc_mcp',file+'.js'),'utf8'),context);

const name = '论文.docx';
const file = '/tmp/' + name;
const list = values => ({Count:values.length, Item:i=>values[i-1]});
const empty = list([]);
let text = '引言\r同一段落\r';
const span = (a,b) => ({
    Start:a, End:b, get Text(){return text.slice(a,b)},
    set Text(s){text=text.slice(0,a)+s+text.slice(b)},
    Fields:empty, InlineShapes:empty, OMaths:empty, Hyperlinks:empty, Revisions:empty
});
const d = {Name:name, FullName:file, TrackRevisions:false, ReadOnly:false,
    Paragraphs:list([{Range:span(0,3), OutlineLevel:1},{Range:span(3,8), OutlineLevel:10}]),
    Content:span(0,8), Range:span, Revisions:empty,
    Comments:list([{Author:'A',Range:{Text:'note'},Scope:span(0,2)}])};
const app = {ActiveDocument:d,Documents:list([d]),Selection:{Range:span(0,2)}};
const wps = (op,args={})=>context.wpsQuery(app,{op,path:file,...args});
assert.equal(wps('headings').rows[0].text,'引言');
assert.equal(wps('search',{text:'段落'}).hits[0].start,5);
assert.equal(wps('comments').items[0].scope.text,'引言');
assert.throws(()=>wps('info',{path:'/wrong.docx'}));
const change = {start:0,original:'引言',text:'绪论'};
assert.equal(wps('replace',change).preview,true);
assert.equal(text.slice(0,2),'引言');
assert.equal(wps('replace',{...change,apply:true}).verified,true);
assert.equal(d.TrackRevisions,false);
assert.throws(()=>wps('replace',{...change,apply:true}));
const jspan = (a,b)=>({startOfContent:()=>a,endOfContent:()=>b,content:()=>text.slice(a,b)});
const wordDoc = {name:()=>name,posixFullName:()=>file,paragraphs:[{textObject:jspan(0,3),
    paragraphFormat:{outlineLevel:()=>'outline level1'}}],textObject:jspan(0,8),
    saved:()=>true,readOnly:()=>false,wordComments:[],revisions:[],trackRevisions:()=>false,
    createRange:({start,end})=>jspan(start,end)};
const activeDocument = wordDoc;
const documents = Object.assign([wordDoc],{byName:()=>wordDoc});
const word = op=>context.wordQuery({activeDocument,documents},{op,path:file});
assert.equal(word('headings').rows[0].text,'绪论');
documents.push(wordDoc);
assert.throws(()=>word('info'),/Ambiguous/);
Object.defineProperty(d,'Range',{value:(a,b)=>Object.defineProperty(span(a,b),'Text',{
    get:()=>text.slice(a,b),set(){throw Error('host failed')}
})});
assert.throws(()=>wps('replace',{start:0,original:'绪论',text:'引言',apply:true}),/host failed/);
assert.equal(d.TrackRevisions,false);
console.log('PASS desktop mock hosts: range, headings, search, comments, path, duplicate, preview, stale text, restoration');
