const assert = require('node:assert/strict');
const test = require('node:test');
const Module = require('node:module');

test('exports dirty and untitled text tabs across groups once, without saving editors', async () => {
    class TabInputText { constructor(uri) { this.uri = uri; } }
    class TabInputTextDiff { constructor(modified) { this.modified = modified; } }
    const a = {toString: () => 'untitled:Untitled-1', scheme: 'untitled'};
    const b = {toString: () => 'file:///b', scheme: 'file'};
    const c = {toString: () => 'file:///c', scheme: 'file'};
    const doc = (uri, body, isDirty, isUntitled=false) => ({uri,getText:()=>body,isDirty,isUntitled});
    const tab = (uri, label) => ({input:new TabInputText(uri),label,isDirty:true});
    let command, written;
    const mock = {
        TabInputText, TabInputTextDiff,
        commands:{registerCommand: (_, cb) => { command=cb; return {}; }},
        workspace:{textDocuments:[doc(a,'latest prompt',true,true),doc(b,'changed',true),doc(c,'saved',false)],fs:{writeFile:async (_,data)=>{written=JSON.parse(data.toString());}}},
        window:{tabGroups:{all:[{tabs:[tab(a,'Draft'),tab(c,'Saved')]},{tabs:[{input:new TabInputTextDiff(b),label:'Changed',isDirty:true},tab(a,'Duplicate'),{input:{},isDirty:true}]}]},showSaveDialog:async()=>({}),showInformationMessage:()=>{},showErrorMessage:()=>{throw new Error('Unexpected failure');}}
    };
    const original = Module._load;
    try {
        Module._load = function(id,...args){return id==='vscode'?mock:original.call(this,id,...args);};
        require('./extension').activate({subscriptions:[],workspaceState:{get:()=> 'scope',update:async()=>{}}});
    } finally { Module._load=original; }
    await command();
    assert.deepEqual(written.drafts.map(x=>x.body),['latest prompt','changed']);
    assert.equal(written.scope,'scope');
});
