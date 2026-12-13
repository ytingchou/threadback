const vscode = require('vscode');
const crypto = require('node:crypto');

function activate(context) {
    context.subscriptions.push(vscode.commands.registerCommand('threadback.exportUnsavedTabs', async () => {
        const drafts = [], seen = new Set();
        let skipped = 0;
        let scope = context.workspaceState.get('threadback.windowId');
        if (!scope) {
            scope = crypto.randomUUID();
            await context.workspaceState.update('threadback.windowId', scope);
        }
        // The official API exposes tab groups only in the current window.
        const docs = new Map(vscode.workspace.textDocuments.map(doc => [doc.uri.toString(), doc]));
        for (const group of vscode.window.tabGroups.all) {
            for (const tab of group.tabs) {
                const input = tab.input;
                const uri = input instanceof vscode.TabInputText ? input.uri : input instanceof vscode.TabInputTextDiff ? input.modified : undefined;
                if (!uri) { if (tab.isDirty) skipped++; continue; }
                const key = uri.toString();
                if (seen.has(key)) continue;
                seen.add(key);
                const doc = docs.get(key);
                if (!doc) { if (tab.isDirty || uri.scheme === 'untitled') skipped++; continue; }
                if (!doc.isDirty && !doc.isUntitled) continue;
                drafts.push({uri: key, title: tab.label || doc.fileName, body: doc.getText()});
            }
        }
        if (!drafts.length) {
            vscode.window.showInformationMessage(`Threadback: no unsaved text tabs available (${skipped} unsupported or unavailable).`);
            return;
        }
        const data = Buffer.from(JSON.stringify({format: 'threadback-vscode-drafts-v1', scope, drafts}), 'utf8');
        if (data.length > 100 * 1024 * 1024 || drafts.some(d => Buffer.byteLength(d.body, 'utf8') > 16 * 1024 * 1024)) {
            vscode.window.showErrorMessage('Threadback export is too large (16 MiB per tab, 100 MiB total). Split the work across windows or export fewer tabs. No files were written.');
            return;
        }
        const target = await vscode.window.showSaveDialog({filters: {'Threadback JSON': ['json']}, saveLabel: 'Export unsaved text tabs'});
        if (!target) return;
        try {
            await vscode.workspace.fs.writeFile(target, data);
            vscode.window.showInformationMessage(`Threadback: exported ${drafts.length} unsaved text tabs (${skipped} unsupported or unavailable). Import the JSON in Threadback. Repeat in other windows.`);
        } catch (error) {
            vscode.window.showErrorMessage(`Threadback export failed: ${error.message}`);
        }
    }));
}
module.exports = {activate};
