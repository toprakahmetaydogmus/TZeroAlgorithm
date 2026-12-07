const test = require('node:test');
const assert = require('node:assert/strict');
const path = require('node:path');
const fs = require('node:fs');
const { spawnSync } = require('node:child_process');

const extRoot = path.resolve(__dirname, '..');
const pkg = JSON.parse(fs.readFileSync(path.join(extRoot, 'package.json'), 'utf8'));

test('terminal command preserves arguments in its explicitly selected shell', () => {
    const core = require('../src/core');
    const args = ['-e', 'process.stdout.write(JSON.stringify(process.argv.slice(1)))', "a b' $HOME;echo BAD"];
    const command = core.buildTerminalCommand(process.execPath, args);
    const windows = process.platform === 'win32';
    const shell = windows ? path.join(process.env.SystemRoot || 'C:\\Windows', 'System32', 'WindowsPowerShell', 'v1.0', 'powershell.exe') : '/bin/sh';
    const result = spawnSync(shell, windows ? ['-NoProfile', '-Command', command] : ['-c', command], { encoding: 'utf8' });
    assert.equal(result.status, 0, result.stderr);
    assert.deepEqual(JSON.parse(result.stdout), [args[2]]);
});

test('package.json defines 11.0.0 metadata, sidebar viewContainer, and commands with zero runtime deps', () => {
    assert.equal(pkg.version, '12.4.4');
    assert.equal(pkg.dependencies === undefined || Object.keys(pkg.dependencies).length === 0, true);
    assert.ok(pkg.contributes.viewsContainers && Array.isArray(pkg.contributes.viewsContainers.activitybar));
    assert.ok(pkg.contributes.views && Array.isArray(pkg.contributes.views.tzeroSidebar));

    const commandIds = new Set(pkg.contributes.commands.map((c) => c.command));
    for (const required of [
        'tzero.init',
        'tzero.compressFile',
        'tzero.showTree',
        'tzero.audit',
        'tzero.openDashboard',
        'tzero.explain',
        'tzero.review',
        'tzero.watch',
        'tzero.golden',
        'tzero.budget',
        'tzero.contracts',
        'tzero.debt',
        'tzero.mutate',
        'tzero.bridge',
        'tzero.mergeHeal',
        'tzero.refreshMetrics',
        'tzero.lspCheck',
        'tzero.hookInstall',
        'tzero.federationImpact',
        'tzero.grounding',
        'tzero.pack',
        'tzero.armor',
        'tzero.auditRea',
        'tzero.agency',
        'tzero.hypervisor',
        'tzero.envInspect',
        'tzero.envPolicy',
        'tzero.localCi',
        'tzero.scanDiagnostics'
    ]) {
        assert.ok(commandIds.has(required), `Missing command: ${required}`);
    }

    assert.ok(Array.isArray(pkg.contributes.menus['view/title']));
    assert.ok(pkg.contributes.menus['view/title'].some((m) => m.command === 'tzero.localCi' && m.when === 'view == tzero.cockpitView'));

    const props = pkg.contributes.configuration.properties;
    assert.ok(props['tzero.executablePath']);
    assert.ok(props['tzero.autoInitOnOpen']);
});

test('core.js resolves executable paths and parses scan JSON cleanly', () => {
    const core = require('../src/core');
    assert.equal(core.resolveExecutable(''), 'tzero');
    assert.equal(core.resolveExecutable('   '), 'tzero');
    assert.equal(core.resolveExecutable('/opt/venv/bin/tzero'), '/opt/venv/bin/tzero');

    const parsed = core.parseScanJson('Log line\n{"workspace_dir": "/tmp/ws", "total_files": 4, "raw_tokens": 1200, "pruned_tokens": 240, "savings_pct": 80.0, "files": []}');
    assert.ok(parsed);
    assert.equal(parsed.total_files, 4);
    assert.equal(parsed.savings_pct, 80.0);
    assert.equal(core.parseScanJson('not-json'), null);
});

test('core.js formats dynamic status bar from real scan metrics', () => {
    const core = require('../src/core');
    const emptyBar = core.formatStatusBar(null, null);
    assert.match(emptyBar.text, /T-Zero:/);
    assert.doesNotMatch(emptyBar.text, /94\.9%/);

    const liveBar = core.formatStatusBar({
        total_files: 12,
        raw_tokens: 10000,
        pruned_tokens: 1500,
        savings_pct: 85.0
    }, { symbolCount: 4, fileName: 'app.py' });
    assert.match(liveBar.text, /85\.0%/);
    assert.match(liveBar.tooltip, /12 files/);
    assert.match(liveBar.tooltip, /app\.py/);
});

test('core.js computes real block-span CodeLens metrics without *6 approximation', () => {
    const core = require('../src/core');
    const pySource = [
        'class Processor:',
        '    def run(self, data: list) -> int:',
        '        acc = 0',
        '        for item in data:',
        '            acc += item * 2',
        '            if acc > 100:',
        '                break',
        '        return acc',
        '',
        'def helper(x: int) -> int:',
        '    y = x + 1',
        '    return y'
    ].join('\n');

    const metrics = core.computeCodeLensMetrics(pySource, 'python');
    assert.equal(metrics.length, 3);
    assert.equal(metrics[0].name, 'Processor');
    assert.equal(metrics[1].name, 'run');
    assert.equal(metrics[2].name, 'helper');
    assert.ok(metrics[0].endLine >= 7);
    assert.ok(metrics[0].rawTokens > metrics[0].signatureTokens);
    assert.ok(metrics[0].savingsPct > 0);
});

test('core.js builds multi-line AST contract from explain JSON or signature fallback', () => {
    const core = require('../src/core');
    const tsSource = [
        'export function packContext(',
        '    workspace: string,',
        '    budget: number',
        '): Promise<string> {',
        '    return Promise.resolve(workspace);',
        '}'
    ].join('\n');

    const fromExplain = core.buildSymbolContract(tsSource, 0, [
        { lineno: 1, name: 'packContext', signatures: ['export function packContext(workspace: string, budget: number): Promise<string>'], docstring: 'Packs workspace context.' }
    ]);
    assert.match(fromExplain, /packContext\(workspace: string, budget: number\)/);
    assert.match(fromExplain, /Packs workspace context/);

    const fallback = core.buildSymbolContract(tsSource, 0, null);
    assert.match(fallback, /budget: number/);
    assert.doesNotMatch(fallback, /Promise\.resolve/);
});

test('core.js renders offline sidebar HTML with live metrics and command dispatch buttons', () => {
    const core = require('../src/core');
    const html = core.buildSidebarHtml({
        metrics: { total_files: 8, raw_tokens: 4000, pruned_tokens: 600, savings_pct: 85.0 },
        lastCommand: 'tzero --debt',
        lastOutput: 'Debt Score: 92/100'
    });
    assert.match(html, /85\.0%/);
    assert.match(html, /tzero\.debt/);
    assert.match(html, /tzero\.golden/);
    assert.match(html, /tzero\.lspCheck/);
    assert.match(html, /tzero\.hookInstall/);
    assert.match(html, /tzero\.federationImpact/);
    assert.match(html, /Debt Score: 92\/100/);
    assert.match(html, /Content-Security-Policy/);
    assert.doesNotMatch(html, /unsafe-inline/);
    assert.doesNotMatch(html, /https?:\/\/cdn\./i);

    const dispatched = [];
    assert.equal(core.dispatchSidebarMessage({ type: 'runCommand', command: 'tzero.audit' }, (c) => dispatched.push(c)), true);
    assert.equal(core.dispatchSidebarMessage({ type: 'runCommand', command: 'workbench.action.terminal.new' }, (c) => dispatched.push(c)), false);
    assert.equal(core.dispatchSidebarMessage({ type: 'badType', command: 'tzero.audit' }, (c) => dispatched.push(c)), false);
    assert.deepEqual(dispatched, ['tzero.audit']);
});

test('core.js quotes terminal args safely and ignores braces inside strings/comments', () => {
    const core = require('../src/core');
    assert.equal(core.quoteTerminalArg("C:\\Users\\a$b\\it's", 'win32'), "'C:\\Users\\a$b\\it''s'");
    assert.equal(core.quoteTerminalArg("/tmp/a$b/it's", 'linux'), "'/tmp/a$b/it'\\''s'");

    const jsWithBraces = [
        'export function parseTemplate(name: string): string {',
        '    const fakeClose = "}"; // ignore } here',
        '    const tail = `}` + name;',
        '    return fakeClose + tail;',
        '}',
        'export function afterFn(): number {',
        '    return 1;',
        '}'
    ].join('\n');
    const metrics = core.computeCodeLensMetrics(jsWithBraces, 'typescript');
    assert.equal(metrics.length, 2);
    assert.equal(metrics[0].endLine, 4);
    assert.equal(metrics[1].endLine, 7);
});

test('extension.js invokes compatible tzero_v3 CLI flags for init and pipe compression', () => {
    const extSrc = fs.readFileSync(path.join(extRoot, 'src', 'extension.js'), 'utf8');
    assert.doesNotMatch(extSrc, /'--ultra'/);
    assert.doesNotMatch(extSrc, /\['--init',\s*wsRoot\]/);
    assert.match(extSrc, /'--pipe'/);
    assert.match(extSrc, /\['--init',\s*'all'\]/);
});

test('extension.js registers v11 commands (lspCheck, hookInstall, federationImpact, grounding, pack)', () => {
    const extSrc = fs.readFileSync(path.join(extRoot, 'src', 'extension.js'), 'utf8');
    assert.match(extSrc, /registerCommand\('tzero\.lspCheck'/);
    assert.match(extSrc, /'--check-arch'/);
    assert.match(extSrc, /registerCommand\('tzero\.hookInstall'/);
    assert.match(extSrc, /'--hook-install',\s*'all'/);
    assert.match(extSrc, /registerCommand\('tzero\.federationImpact'/);
    assert.match(extSrc, /showInputBox/);
    assert.match(extSrc, /'--federation',\s*'impact',\s*'--federation-symbol'/);
    assert.match(extSrc, /registerCommand\('tzero\.grounding'/);
    assert.match(extSrc, /'--grounding-contract'/);
    assert.match(extSrc, /registerCommand\('tzero\.pack'/);
    assert.match(extSrc, /'--pack'/);
    assert.match(extSrc, /registerCommand\('tzero\.agency'/);
    assert.match(extSrc, /'agency',\s*'pr-review'/);
    assert.match(extSrc, /registerCommand\('tzero\.hypervisor'/);
    assert.match(extSrc, /'hypervisor',\s*'status'/);
});

test('core.js exposes agency and hypervisor commands in sidebar actions', () => {
    const core = require('../src/core');
    const html = core.buildSidebarHtml({
        metrics: { total_files: 3, raw_tokens: 1000, pruned_tokens: 150, savings_pct: 85.0 },
        lastCommand: 'tzero agency pr-review',
        lastOutput: 'Readiness: 95/100'
    });
    assert.match(html, /tzero\.agency/);
    assert.match(html, /tzero\.hypervisor/);
});

test('core.js parses EnvCloak inspect JSON and policy output without exposing raw secrets', () => {
    const core = require('../src/core');
    const inspectStdout = JSON.stringify({
        exists: true,
        path: '.env',
        cloaked_text: 'OPENAI_API_KEY=sk-pro***[REDACTED:openai_project|len=48|ref=TZREF_1a2b3c4d]',
        variables: [
            {
                name: 'OPENAI_API_KEY',
                provider: 'openai_project',
                label: 'OpenAI Project API Key',
                ref: 'TZREF_1a2b3c4d',
                masked_value: 'sk-pro***[REDACTED:openai_project|len=48|ref=TZREF_1a2b3c4d]'
            }
        ],
        total_variables: 1,
        masked_variables: 1
    });
    const parsed = core.parseEnvInspectJson(inspectStdout);
    assert.ok(parsed);
    assert.equal(parsed.exists, true);
    assert.equal(parsed.masked_variables, 1);
    assert.equal(parsed.variables[0].ref, 'TZREF_1a2b3c4d');

    const policyFromJson = core.parseEnvPolicyOutput('{"mode": "cloaked", "source": ".tzero.env_policy.json", "prefix_len": 6}');
    assert.deepEqual(policyFromJson, { mode: 'cloaked', source: '.tzero.env_policy.json', prefix_len: 6 });

    const policyFromText = core.parseEnvPolicyOutput("[EnvCloak] Policy set to 'ask' in /ws/.tzero.env_policy.json");
    assert.deepEqual(policyFromText, { mode: 'ask', source: '.tzero.env_policy.json', prefix_len: 6 });

    const report = core.formatEnvInspectReport(parsed, policyFromText);
    assert.match(report, /Protection Policy : ask/);
    assert.match(report, /TZREF_1a2b3c4d/);
    assert.match(report, /openai_project/);
    assert.match(report, /\[REDACTED:openai_project/);

    assert.equal(core.parseEnvInspectJson('invalid'), null);
    assert.equal(core.parseEnvPolicyOutput('nothing here'), null);
});

test('core.js parses and formats Local CI JSON reports cleanly', () => {
    const core = require('../src/core');
    const ciJson = JSON.stringify({
        workspace: '/repo',
        passed: false,
        total_steps: 2,
        passed_steps: 1,
        failed_steps: 1,
        total_duration: 1.45,
        estimated_actions_minutes_saved: 4.5,
        steps: [
            { name: 'Zero-Leak Security', passed: true, duration: 0.25, output: 'Clean', error: '' },
            { name: 'Unit Tests', passed: false, duration: 1.2, output: '', error: '1 test failed' }
        ]
    });
    const parsed = core.parseLocalCiJson(`Banner\n${ciJson}`);
    assert.ok(parsed);
    assert.equal(parsed.passed, false);
    assert.equal(parsed.failed_steps, 1);
    assert.equal(parsed.steps.length, 2);

    const formatted = core.formatLocalCiReport(parsed);
    assert.match(formatted, /\[FAILED\]/);
    assert.match(formatted, /\[PASS\] Zero-Leak Security/);
    assert.match(formatted, /\[FAIL\] Unit Tests/);
    assert.match(formatted, /1 test failed/);
    assert.match(formatted, /~4\.5m/);
    assert.equal(core.parseLocalCiJson('not-ci-json'), null);
});

test('core.js parses AST audit, SARIF 2.1.0, and Zero-Leak JSON findings into normalized diagnostics', () => {
    const core = require('../src/core');
    const ws = path.resolve('/workspace/demo');

    const auditJson = JSON.stringify({
        audited_files: 2,
        total_issues: 2,
        issues: [
            { file: 'src/app.py', line: 12, severity: 'CRITICAL', message: 'Syntax Error', rule: 'T-003' },
            { file: 'src/util.py', line: 5, severity: 'WARNING', message: 'Too many args', rule: 'T-004' }
        ]
    });
    const auditDiags = core.parseAuditDiagnostics(auditJson, ws);
    assert.equal(auditDiags.length, 2);
    assert.equal(auditDiags[0].file, path.resolve(ws, 'src/app.py'));
    assert.equal(auditDiags[0].line, 11);
    assert.equal(auditDiags[0].severity, 'error');
    assert.equal(auditDiags[1].severity, 'warning');

    const sarifJson = JSON.stringify({
        version: '2.1.0',
        runs: [{
            results: [{
                ruleId: 'ZL-001',
                level: 'error',
                message: { text: 'Hardcoded OpenAI key' },
                locations: [{
                    physicalLocation: {
                        artifactLocation: { uri: 'config/keys.py' },
                        region: { startLine: 3, startColumn: 5, endLine: 3, endColumn: 42 }
                    }
                }]
            }]
        }]
    });
    const sarifDiags = core.parseAuditDiagnostics(sarifJson, ws);
    assert.equal(sarifDiags.length, 1);
    assert.equal(sarifDiags[0].file, path.resolve(ws, 'config/keys.py'));
    assert.equal(sarifDiags[0].line, 2);
    assert.equal(sarifDiags[0].col, 4);
    assert.equal(sarifDiags[0].severity, 'error');
    assert.equal(sarifDiags[0].rule, 'ZL-001');

    const zeroLeakJson = JSON.stringify({
        violations: [
            { file: 'env.py', line: 7, severity: 'HIGH', description: 'AWS key leaked', pattern: 'AWS_ACCESS_KEY' }
        ]
    });
    const zlDiags = core.parseAuditDiagnostics(zeroLeakJson, ws);
    assert.equal(zlDiags.length, 1);
    assert.equal(zlDiags[0].severity, 'error');
    assert.equal(zlDiags[0].rule, 'AWS_ACCESS_KEY');

    assert.deepEqual(core.parseAuditDiagnostics('', ws), []);
    assert.deepEqual(core.parseAuditDiagnostics('CLI not found', ws), []);
});

test('core.js parses telemetry & cost JSON and renders escaped ROI ($) in sidebar', () => {
    const core = require('../src/core');
    const tel = core.parseTelemetryJson(JSON.stringify({
        days: 30,
        runs: 14,
        raw_tokens: 200000,
        pruned_tokens: 20000,
        saved_tokens: 180000,
        reduction_pct: 90.0,
        usd_saved: 0.54,
        by_command: [{ command: 'pack<script>xss</script>', runs: 5, saved_tokens: 100000, usd_saved: 0.3 }]
    }));
    assert.ok(tel);
    assert.equal(tel.runs, 14);
    assert.equal(tel.usd_saved, 0.54);

    const cost = core.parseCostJson(JSON.stringify({
        total_files: 10,
        raw_tokens: 100000,
        tzero_pruned_tokens: 10000,
        tokens_saved: 90000,
        reduction_pct: 90.0,
        comparisons: [
            { model: 'Anthropic Claude 3.5 Sonnet', savings_per_query: 0.27, monthly_team_savings_usd: 1485.0 }
        ]
    }));
    assert.ok(cost);
    assert.equal(cost.comparisons.length, 1);

    const html = core.buildSidebarHtml({
        metrics: { total_files: 10, raw_tokens: 100000, pruned_tokens: 10000, savings_pct: 90.0 },
        telemetry: tel,
        cost,
        envPolicy: { mode: 'cloaked<img src=x>' },
        lastCommand: 'tzero local-ci --json',
        lastOutput: 'All 6 gates passed'
    });
    assert.match(html, /Live Telemetry &amp; ROI \(\$\)/);
    assert.match(html, /\$0\.54/);
    assert.match(html, /\$1,485\.00\/mo/);
    assert.match(html, /\$0\.27\/q/);
    assert.match(html, /tzero\.envInspect/);
    assert.match(html, /tzero\.envPolicy/);
    assert.match(html, /tzero\.localCi/);
    assert.match(html, /tzero\.scanDiagnostics/);
    assert.doesNotMatch(html, /<script>xss<\/script>/);
    assert.match(html, /&lt;script&gt;xss&lt;\/script&gt;/);
    assert.doesNotMatch(html, /<img src=x>/);
    assert.match(html, /cloaked&lt;img src=x&gt;/);

    const dispatched = [];
    for (const cmd of ['tzero.envInspect', 'tzero.envPolicy', 'tzero.localCi', 'tzero.scanDiagnostics']) {
        assert.equal(core.dispatchSidebarMessage({ type: 'runCommand', command: cmd }, (c) => dispatched.push(c)), true);
    }
    assert.deepEqual(dispatched, ['tzero.envInspect', 'tzero.envPolicy', 'tzero.localCi', 'tzero.scanDiagnostics']);
});

test('extension.js wires EnvCloak, Local CI, and Problems diagnostics safely even when CLI is missing or workspace is untrusted', () => {
    const extSrc = fs.readFileSync(path.join(extRoot, 'src', 'extension.js'), 'utf8');
    assert.match(extSrc, /createDiagnosticCollection\('tzero'\)/);
    assert.match(extSrc, /onDidOpenTextDocument/);
    assert.match(extSrc, /onDidSaveTextDocument/);
    assert.match(extSrc, /registerCommand\('tzero\.envInspect'/);
    assert.match(extSrc, /registerCommand\('tzero\.envPolicy'/);
    assert.match(extSrc, /registerCommand\('tzero\.localCi'/);
    assert.match(extSrc, /registerCommand\('tzero\.scanDiagnostics'/);

    const Module = require('node:module');
    const originalLoad = Module._load;
    const registeredCommands = new Map();
    const diagnosticCollections = [];
    const warnings = [];
    const subscriptions = [];

    const mockVscode = {
        StatusBarAlignment: { Right: 2 },
        DiagnosticSeverity: { Error: 0, Warning: 1, Information: 2 },
        Range: class { constructor(sl, sc, el, ec) { this.sl = sl; this.sc = sc; this.el = el; this.ec = ec; } },
        Diagnostic: class { constructor(range, message, severity) { this.range = range; this.message = message; this.severity = severity; } },
        CodeLens: class { constructor(range, command) { this.range = range; this.command = command; } },
        EventEmitter: class { constructor() { this.event = () => ({ dispose() {} }); } fire() {} dispose() {} },
        Uri: { file: (p) => ({ fsPath: p, scheme: 'file' }), parse: (u) => ({ toString: () => u }) },
        workspace: {
            isTrusted: false,
            workspaceFolders: [{ uri: { fsPath: extRoot } }],
            textDocuments: [],
            getConfiguration: () => ({ get: (k) => (k === 'executablePath' ? 'nonexistent-tzero-cli-binary' : false) }),
            onDidOpenTextDocument: () => ({ dispose() {} }),
            onDidSaveTextDocument: () => ({ dispose() {} })
        },
        window: {
            activeTextEditor: null,
            createOutputChannel: () => ({ clear() {}, appendLine() {}, show() {}, dispose() {} }),
            createStatusBarItem: () => ({ show() {}, dispose() {} }),
            registerWebviewViewProvider: () => ({ dispose() {} }),
            onDidChangeActiveTextEditor: () => ({ dispose() {} }),
            showInformationMessage: async () => undefined,
            showWarningMessage: async (msg) => { warnings.push(msg); return undefined; },
            showErrorMessage: async () => undefined,
            showQuickPick: async () => undefined
        },
        languages: {
            createDiagnosticCollection: (name) => {
                const col = { name, cleared: false, entries: new Map(), clear() { this.cleared = true; this.entries.clear(); }, set(u, d) { this.entries.set(u.fsPath, d); }, dispose() {} };
                diagnosticCollections.push(col);
                return col;
            },
            registerCodeLensProvider: () => ({ dispose() {} })
        },
        commands: {
            registerCommand: (id, fn) => {
                registeredCommands.set(id, fn);
                return { dispose() {} };
            },
            executeCommand: async () => undefined
        }
    };

    Module._load = function (request, parent, isMain) {
        if (request === 'vscode') {
            return mockVscode;
        }
        return originalLoad.apply(this, arguments);
    };

    try {
        const extPath = require.resolve('../src/extension.js');
        delete require.cache[extPath];
        const ext = require('../src/extension.js');
        ext.activate({
            subscriptions,
            globalState: {
                get: (_k, def) => def,
                update: async () => undefined
            }
        });

        assert.equal(diagnosticCollections.length, 1);
        assert.equal(diagnosticCollections[0].name, 'tzero');
        assert.ok(registeredCommands.has('tzero.envInspect'));
        assert.ok(registeredCommands.has('tzero.envPolicy'));
        assert.ok(registeredCommands.has('tzero.localCi'));
        assert.ok(registeredCommands.has('tzero.scanDiagnostics'));

        // Untrusted workspace must not throw when invoking commands
        return Promise.all([
            registeredCommands.get('tzero.scanDiagnostics')(),
            registeredCommands.get('tzero.envInspect')(),
            registeredCommands.get('tzero.localCi')()
        ]).then(() => {
            assert.ok(warnings.length >= 3);
            for (const sub of subscriptions) {
                if (sub && typeof sub.dispose === 'function') {
                    sub.dispose();
                }
            }
        });
    } finally {
        Module._load = originalLoad;
    }
});

test('extension.js handles missing tzero CLI gracefully in trusted workspace on open/save/commands', async () => {
    const Module = require('node:module');
    const originalLoad = Module._load;
    const registeredCommands = new Map();
    const errors = [];
    const subscriptions = [];
    let openHandler = null;
    let saveHandler = null;

    const mockVscode = {
        StatusBarAlignment: { Right: 2 },
        DiagnosticSeverity: { Error: 0, Warning: 1, Information: 2 },
        Range: class { constructor(sl, sc, el, ec) { this.sl = sl; this.sc = sc; this.el = el; this.ec = ec; } },
        Diagnostic: class { constructor(range, message, severity) { this.range = range; this.message = message; this.severity = severity; } },
        CodeLens: class { constructor(range, command) { this.range = range; this.command = command; } },
        EventEmitter: class { constructor() { this.event = () => ({ dispose() {} }); } fire() {} dispose() {} },
        Uri: { file: (p) => ({ fsPath: p, scheme: 'file' }), parse: (u) => ({ toString: () => u }) },
        workspace: {
            isTrusted: true,
            workspaceFolders: [{ uri: { fsPath: extRoot } }],
            textDocuments: [],
            getConfiguration: () => ({ get: (k) => (k === 'executablePath' ? 'nonexistent-tzero-cli-binary-xyz' : false) }),
            onDidOpenTextDocument: (fn) => { openHandler = fn; return { dispose() {} }; },
            onDidSaveTextDocument: (fn) => { saveHandler = fn; return { dispose() {} }; }
        },
        window: {
            activeTextEditor: null,
            createOutputChannel: () => ({ clear() {}, appendLine() {}, show() {}, dispose() {} }),
            createStatusBarItem: () => ({ show() {}, dispose() {} }),
            registerWebviewViewProvider: () => ({ dispose() {} }),
            onDidChangeActiveTextEditor: () => ({ dispose() {} }),
            showInformationMessage: async () => undefined,
            showWarningMessage: async () => undefined,
            showErrorMessage: async (msg) => { errors.push(msg); return undefined; },
            showQuickPick: async () => undefined
        },
        languages: {
            createDiagnosticCollection: () => ({ clear() {}, set() {}, dispose() {} }),
            registerCodeLensProvider: () => ({ dispose() {} })
        },
        commands: {
            registerCommand: (id, fn) => { registeredCommands.set(id, fn); return { dispose() {} }; },
            executeCommand: async () => undefined
        }
    };

    Module._load = function (request) {
        if (request === 'vscode') {
            return mockVscode;
        }
        return originalLoad.apply(this, arguments);
    };

    try {
        const extPath = require.resolve('../src/extension.js');
        delete require.cache[extPath];
        const ext = require('../src/extension.js');
        ext.activate({
            subscriptions,
            globalState: { get: (_k, def) => def, update: async () => undefined }
        });

        // Trigger open/save hooks without throwing
        openHandler({ uri: { scheme: 'file' }, fileName: path.join(extRoot, 'src', 'core.js'), getText: () => '', languageId: 'javascript' });
        saveHandler({ uri: { scheme: 'file' }, fileName: path.join(extRoot, 'src', 'core.js'), getText: () => '', languageId: 'javascript' });

        await registeredCommands.get('tzero.scanDiagnostics')();
        await registeredCommands.get('tzero.envInspect')();
        await registeredCommands.get('tzero.localCi')();

        assert.equal(errors.length, 3);
    } finally {
        for (const sub of subscriptions) {
            if (sub && typeof sub.dispose === 'function') {
                sub.dispose();
            }
        }
        Module._load = originalLoad;
    }
});

