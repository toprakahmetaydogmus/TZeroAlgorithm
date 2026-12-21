'use strict';

const vscode = require('vscode');
const { execFile } = require('node:child_process');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const core = require('./core');

function getConfig() {
    return vscode.workspace.getConfiguration('tzero');
}

function getExecutablePath() {
    return core.resolveExecutable(getConfig().get('executablePath'));
}

function getWorkspaceRoot() {
    const folders = vscode.workspace.workspaceFolders;
    if (folders && folders.length > 0) {
        return folders[0].uri.fsPath;
    }
    return undefined;
}

function isWorkspaceTrusted() {
    return vscode.workspace.isTrusted !== false;
}

function runTZeroCli(args, cwd, stdinText) {
    const exe = getExecutablePath();
    return new Promise((resolve, reject) => {
        const child = execFile(
            exe,
            args,
            { cwd: cwd || os.tmpdir(), maxBuffer: 8 * 1024 * 1024 },
            (error, stdout, stderr) => {
                if (error && !stdout) {
                    reject(new Error(stderr || error.message));
                    return;
                }
                resolve({ stdout: stdout || '', stderr: stderr || '', exitCode: error ? error.code : 0 });
            }
        );
        if (stdinText !== undefined && stdinText !== null && child.stdin) {
            child.stdin.write(stdinText);
            child.stdin.end();
        }
    });
}

function runInTerminal(args) {
    const exe = getExecutablePath();
    const command = core.buildTerminalCommand(exe, args);
    // The quoting rules above target PowerShell on Windows and POSIX sh elsewhere;
    // do not send them to an arbitrary user-configured shell such as cmd.exe.
    const windows = process.platform === 'win32';
    const shellPath = windows
        ? path.join(process.env.SystemRoot || 'C:\\Windows', 'System32', 'WindowsPowerShell', 'v1.0', 'powershell.exe')
        : '/bin/sh';
    const term = vscode.window.createTerminal({ name: 'T-Zero Architect', shellPath });
    term.show();
    term.sendText(command);
}

function activate(context) {
    const outputChannel = vscode.window.createOutputChannel('T-Zero Architect');
    const diagnosticCollection = vscode.languages.createDiagnosticCollection('tzero');
    const codeLensEmitter = new vscode.EventEmitter();
    const explainCache = new Map();

    const state = {
        metrics: null,
        telemetry: null,
        cost: null,
        envPolicy: null,
        activeFileStats: null,
        lastCommand: 'None',
        lastOutput: 'Initializing T-Zero workspace telemetry...',
        sidebarView: null
    };

    const statusBar = vscode.window.createStatusBarItem(vscode.StatusBarAlignment.Right, 100);
    statusBar.command = 'tzero.openMenu';
    statusBar.show();

    const tierBadge = vscode.window.createStatusBarItem(vscode.StatusBarAlignment.Right, 99);
    tierBadge.command = 'tzero.openMenu';
    function updateTierBadge(isPro, planLabel) {
        if (isPro) {
            tierBadge.text = `$(verified) TZero: Pro${planLabel ? ` (${planLabel})` : ''}`;
            tierBadge.tooltip = 'TZeroAlgorithm Pro license active. Click to open T-Zero Command Center.';
        } else {
            tierBadge.text = 'TZero: Free';
            tierBadge.tooltip = 'TZeroAlgorithm Free Core (AGPL-3.0). Run `tzero activate <TX_HASH>` or set `tzero.licenseKey` to unlock Pro.';
        }
        tierBadge.show();
    }
    updateTierBadge(Boolean((getConfig().get('licenseKey') || '').trim()), '');

    function updateUiTelemetry() {
        const bar = core.formatStatusBar(state.metrics, state.activeFileStats);
        statusBar.text = bar.text;
        statusBar.tooltip = bar.tooltip;
        if (state.sidebarView) {
            state.sidebarView.webview.html = core.buildSidebarHtml(state);
        }
    }

    function updateActiveEditorMetrics(editor) {
        if (!editor || !editor.document || editor.document.isUntitled) {
            state.activeFileStats = null;
            updateUiTelemetry();
            return;
        }
        const doc = editor.document;
        const symbols = core.computeCodeLensMetrics(doc.getText(), doc.languageId);
        state.activeFileStats = {
            fileName: path.basename(doc.fileName),
            symbolCount: symbols.length
        };
        updateUiTelemetry();
    }

    async function runOptionalJson(primaryArgs, fallbackArgs, parserFn, cwd) {
        for (const args of [primaryArgs, fallbackArgs].filter(Boolean)) {
            try {
                const res = await runTZeroCli(args, cwd);
                const parsed = parserFn(res.stdout);
                if (parsed) {
                    return parsed;
                }
            } catch (_) {
                // Graceful fallback when optional telemetry/policy CLI subcommands are unavailable
            }
        }
        return null;
    }

    async function refreshWorkspaceMetrics() {
        const wsRoot = getWorkspaceRoot();
        if (!wsRoot || !isWorkspaceTrusted()) {
            updateUiTelemetry();
            return;
        }
        try {
            const [scanOutcome, telData, costData, policyData] = await Promise.all([
                runTZeroCli(['--scan', wsRoot, '--format', 'json'], wsRoot).catch((err) => ({ error: err })),
                runOptionalJson(['--telemetry', wsRoot, '--format', 'json'], ['telemetry', '--json'], core.parseTelemetryJson, wsRoot),
                runOptionalJson(['--cost', wsRoot, '--format', 'json'], ['--cost', wsRoot, '--json'], core.parseCostJson, wsRoot),
                runOptionalJson(['env', 'policy', '--dir', wsRoot], null, core.parseEnvPolicyOutput, wsRoot)
            ]);

            if (telData) {
                state.telemetry = telData;
            }
            if (costData) {
                state.cost = costData;
            }
            if (policyData) {
                state.envPolicy = policyData;
            }

            if (scanOutcome && !scanOutcome.error) {
                const parsed = core.parseScanJson(scanOutcome.stdout);
                if (parsed) {
                    state.metrics = parsed;
                    state.lastCommand = 'tzero --scan --format json';
                    state.lastOutput = `Scanned ${parsed.total_files} files | ~${parsed.pruned_tokens} vs ${parsed.raw_tokens} tokens (${parsed.savings_pct}% saved)`;
                }
            } else if (scanOutcome && scanOutcome.error) {
                state.lastOutput = `Scan telemetry unavailable: ${scanOutcome.error.message}`;
            }
        } catch (err) {
            state.lastOutput = `Scan telemetry unavailable: ${err.message}`;
        }
        updateUiTelemetry();
    }

    function toVsCodeSeverity(sev) {
        if (sev === 'error') {
            return vscode.DiagnosticSeverity.Error;
        }
        if (sev === 'warning') {
            return vscode.DiagnosticSeverity.Warning;
        }
        return vscode.DiagnosticSeverity.Information;
    }

    async function refreshDiagnostics(targetDir, { interactive = false } = {}) {
        if (!isWorkspaceTrusted()) {
            diagnosticCollection.clear();
            if (interactive) {
                vscode.window.showWarningMessage('T-Zero: Security & AST diagnostics are disabled in untrusted workspaces.');
            }
            return [];
        }

        const scanDir = targetDir || getWorkspaceRoot();
        if (!scanDir) {
            return [];
        }

        try {
            const res = await runTZeroCli(['--audit', scanDir, '--format', 'json'], scanDir);
            const findings = core.parseAuditDiagnostics(res.stdout, scanDir);
            const grouped = new Map();
            for (const f of findings) {
                const range = new vscode.Range(f.line, f.col, f.endLine, f.endCol);
                const diag = new vscode.Diagnostic(range, f.message, toVsCodeSeverity(f.severity));
                diag.source = 'tzero';
                diag.code = f.rule;
                if (!grouped.has(f.file)) {
                    grouped.set(f.file, []);
                }
                grouped.get(f.file).push(diag);
            }
            diagnosticCollection.clear();
            for (const [filePath, diags] of grouped.entries()) {
                diagnosticCollection.set(vscode.Uri.file(filePath), diags);
            }
            return findings;
        } catch (err) {
            if (interactive) {
                vscode.window.showErrorMessage(`T-Zero diagnostics failed: ${err.message}`);
            }
            return [];
        }
    }

    let diagTimer = null;
    function scheduleDiagnosticsRefresh(doc) {
        if (!isWorkspaceTrusted()) {
            return;
        }
        if (doc && doc.uri && doc.uri.scheme !== 'file') {
            return;
        }
        const scanDir = getWorkspaceRoot() || (doc && doc.fileName ? path.dirname(doc.fileName) : undefined);
        if (!scanDir) {
            return;
        }
        if (diagTimer) {
            clearTimeout(diagTimer);
        }
        diagTimer = setTimeout(() => {
            diagTimer = null;
            refreshDiagnostics(scanDir, { interactive: false }).catch(() => {});
        }, 450);
    }

    async function executeOutputCommand(label, args, cwd, showDocLanguage) {
        try {
            const res = await runTZeroCli(args, cwd || getWorkspaceRoot());
            const combined = (res.stdout || res.stderr || '').trim();
            state.lastCommand = `tzero ${args.join(' ')}`;
            state.lastOutput = combined.slice(0, 4000) || '(no output)';
            outputChannel.clear();
            outputChannel.appendLine(`$ ${getExecutablePath()} ${args.join(' ')}`);
            outputChannel.appendLine(combined);
            outputChannel.show(true);
            updateUiTelemetry();
            if (showDocLanguage && combined) {
                const doc = await vscode.workspace.openTextDocument({ content: combined, language: showDocLanguage });
                await vscode.window.showTextDocument(doc);
            } else {
                vscode.window.showInformationMessage(`T-Zero: ${label} complete.`);
            }
        } catch (err) {
            state.lastCommand = `tzero ${args.join(' ')}`;
            state.lastOutput = `Error: ${err.message}`;
            updateUiTelemetry();
            vscode.window.showErrorMessage(`T-Zero ${label} failed: ${err.message}`);
        }
    }

    const sidebarProvider = {
        resolveWebviewView(webviewView) {
            state.sidebarView = webviewView;
            webviewView.webview.options = { enableScripts: true };
            webviewView.webview.html = core.buildSidebarHtml(state);
            webviewView.webview.onDidReceiveMessage((msg) => {
                core.dispatchSidebarMessage(msg, (cmd) => vscode.commands.executeCommand(cmd));
            });
        }
    };

    let promptedStarThisSession = false;

    async function maybePromptForStar(reasonText, { force = false } = {}) {
        const starDismissed = context.globalState.get('tzero.starDismissed_v12', false);
        if (starDismissed || promptedStarThisSession) {
            return;
        }
        if (!force) {
            const launches = context.globalState.get('tzero.launchCount_v12', 0);
            if (launches !== 1 && launches % 10 !== 0) {
                return;
            }
        }
        promptedStarThisSession = true;
        try {
            const choice = await vscode.window.showInformationMessage(
                reasonText,
                '⭐ Star on GitHub',
                'Later',
                'Already Starred'
            );
            if (choice === '⭐ Star on GitHub') {
                await vscode.env.openExternal(vscode.Uri.parse('https://github.com/toprakahmetaydogmus/TZeroAlgorithm'));
                await context.globalState.update('tzero.starDismissed_v12', true);
                await context.globalState.update('tzero.hasPromptedStar_v12', true);
            } else if (choice === 'Already Starred') {
                await context.globalState.update('tzero.starDismissed_v12', true);
                await context.globalState.update('tzero.hasPromptedStar_v12', true);
            }
        } catch (_) {
            // Ignore if window is disposed
        }
    }

    const starCmd = vscode.commands.registerCommand('tzero.star', async () => {
        try {
            await vscode.env.openExternal(vscode.Uri.parse('https://github.com/toprakahmetaydogmus/TZeroAlgorithm'));
            await context.globalState.update('tzero.starDismissed_v12', true);
            await context.globalState.update('tzero.hasPromptedStar_v12', true);
            vscode.window.showInformationMessage('⭐ Thank you for supporting T-Zero on GitHub!');
        } catch (_) {}
    });

    const sponsorCmd = vscode.commands.registerCommand('tzero.sponsor', async () => {
        await vscode.env.openExternal(vscode.Uri.parse('https://github.com/sponsors/toprakahmetaydogmus'));
    });

    const upgradeProCmd = vscode.commands.registerCommand('tzero.upgradePro', async () => {
        const wallet = '0xF36Cd453f9F2bE91647C006C46ff66fB41d9F0c5';
        const pick = await vscode.window.showQuickPick(
            [
                { label: 'Copy Wallet (USDC on Base/Arbitrum ~$0.01 fee)', description: wallet, action: 'copy' },
                { label: 'Enter TX_HASH or Manual TZERO1. License Key', description: 'Runs tzero login', action: 'login' },
                { label: 'Email for Manual Key / Invoice', description: 'toprakahmetileq@gmail.com', action: 'email' }
            ],
            { placeHolder: 'TZeroAlgorithm Pro: $20/1mo · $40/2mo · $80/5mo (+1mo bonus)' }
        );
        if (!pick) {
            return;
        }
        if (pick.action === 'copy') {
            await vscode.env.clipboard.writeText(wallet);
            vscode.window.showInformationMessage(`Copied wallet: ${wallet} (USDC on Base/Arbitrum or Ethereum Mainnet)`);
        } else if (pick.action === 'email') {
            await vscode.env.openExternal(vscode.Uri.parse('mailto:toprakahmetileq@gmail.com?subject=TZeroAlgorithm%20Pro%20License'));
        } else if (pick.action === 'login') {
            const cred = await vscode.window.showInputBox({
                prompt: 'Paste your Base/Arbitrum/Ethereum TX_HASH (0x...) or manual TZERO1. license key'
            });
            if (cred && cred.trim()) {
                await executeOutputCommand('Pro Activation', ['login', cred.trim()], getWorkspaceRoot());
            }
        }
    });

    const enterpriseCmd = vscode.commands.registerCommand('tzero.enterprise', async () => {
        await vscode.env.openExternal(vscode.Uri.parse('mailto:toprakahmetileq@gmail.com?subject=TZeroAlgorithm%20Enterprise%20License'));
    });

    const refreshMetricsCmd = vscode.commands.registerCommand('tzero.refreshMetrics', async () => {
        await refreshWorkspaceMetrics();
    });

    const openMenuCmd = vscode.commands.registerCommand('tzero.openMenu', async () => {
        const items = [
            { label: '$(heart) Sponsor T-Zero (GitHub Sponsors)', command: 'tzero.sponsor' },
            { label: '$(verified) Switch to TZeroAlgorithm Pro ($20/1mo · $40/2mo · $80/5mo)', command: 'tzero.upgradePro' },
            { label: '$(organization) Switch to Enterprise (Special — Email)', command: 'tzero.enterprise' },
            { label: '$(star-full) ⭐ Star on GitHub (Official Repo)', command: 'tzero.star' },
            { label: '$(sync) Refresh Live AST Telemetry', command: 'tzero.refreshMetrics' },
            { label: '$(key) EnvCloak Inspect Masked Secrets (env inspect)', command: 'tzero.envInspect' },
            { label: '$(lock) EnvCloak Set .env Access Policy (deny / ask / cloaked)', command: 'tzero.envPolicy' },
            { label: '$(check-all) Run Local CI Verification (local-ci)', command: 'tzero.localCi' },
            { label: '$(warning) Refresh Problems Pane Diagnostics (--audit)', command: 'tzero.scanDiagnostics' },
            { label: '$(rocket) Initialize Workspace (tzero --init)', command: 'tzero.init' },
            { label: '$(list-tree) View Workspace Context Tree', command: 'tzero.showTree' },
            { label: '$(shield) Zero-Leak Secret Audit', command: 'tzero.audit' },
            { label: '$(file-code) Explain Active File (--explain)', command: 'tzero.explain' },
            { label: '$(file-zip) Compress Active File AST to Clipboard', command: 'tzero.compressFile' },
            { label: '$(pulse) Tech Debt & Code Health (--debt)', command: 'tzero.debt' },
            { label: '$(package) Token Budget & Certificate (--budget)', command: 'tzero.budget' },
            { label: '$(verified) Public API Contracts Audit (--contracts)', command: 'tzero.contracts' },
            { label: '$(checklist) Golden AST Signature Baseline (--golden)', command: 'tzero.golden' },
            { label: '$(beaker) AST Mutation Test Suite (--mutate)', command: 'tzero.mutate' },
            { label: '$(arrow-swap) Polyglot Type Bridge (--bridge)', command: 'tzero.bridge' },
            { label: '$(git-merge) Semantic 3-Way Merge Healer (--merge-heal)', command: 'tzero.mergeHeal' },
            { label: '$(shield) Check Architecture & Zero-Leak Diagnostics (--check-arch)', command: 'tzero.lspCheck' },
            { label: '$(lock) Copy Immutable AST Grounding Contract (--grounding-contract)', command: 'tzero.grounding' },
            { label: '$(archive) Pack Repository to Token Budget (--pack)', command: 'tzero.pack' },
            { label: '$(plug) Install AI Lifecycle Hooks (--hook-install all)', command: 'tzero.hookInstall' },
            { label: '$(repo-forked) Cross-Repo Federation Impact (--federation impact)', command: 'tzero.federationImpact' },
            { label: '$(eye) Autonomous PR Review (--review)', command: 'tzero.review' },
            { label: '$(organization) T-Zero Agency PR Review & 640 Blueprints (agency pr-review)', command: 'tzero.agency' },
            { label: '$(circuit-board) Swarm Hypervisor & VRAM Scheduler (hypervisor status)', command: 'tzero.hypervisor' },
            { label: '$(watch) Live AST Context Watcher (--watch)', command: 'tzero.watch' },
            { label: '$(tools) System Diagnostics (--doctor)', command: 'tzero.doctor' },
            { label: '$(globe) Launch Local Web Dashboard', command: 'tzero.openDashboard' }
        ];
        const picked = await vscode.window.showQuickPick(items, { placeHolder: 'T-Zero Context Architect Command Center (v12.4.4)' });
        if (picked) {
            vscode.commands.executeCommand(picked.command);
        }
    });

    const initCmd = vscode.commands.registerCommand('tzero.init', async () => {
        const wsRoot = getWorkspaceRoot();
        if (!wsRoot) {
            vscode.window.showErrorMessage('Please open a workspace folder before running T-Zero init.');
            return;
        }
        await executeOutputCommand('Workspace Init', ['--init', 'all'], wsRoot);
        await refreshWorkspaceMetrics();
        maybePromptForStar(
            '⚡ T-Zero MCP initialized! Enjoying local 85–95% AST token compression? Drop a ⭐ on GitHub to support free open-source tooling.',
            { force: true }
        );
    });

    const compressFileCmd = vscode.commands.registerCommand('tzero.compressFile', async () => {
        const editor = vscode.window.activeTextEditor;
        if (!editor) {
            vscode.window.showWarningMessage('No active editor found to compress.');
            return;
        }
        const filePath = editor.document.fileName;
        const rawText = editor.document.getText();
        const res = await runTZeroCli(['--pipe', path.basename(filePath)], path.dirname(filePath), rawText).catch((err) => {
            vscode.window.showErrorMessage(`T-Zero compress failed: ${err.message}`);
            return null;
        });
        if (res && res.stdout) {
            await vscode.env.clipboard.writeText(res.stdout);
            vscode.window.showInformationMessage(`T-Zero compressed AST of ${path.basename(filePath)} copied to clipboard.`);
            maybePromptForStar(
                '⚡ T-Zero compressed your AST context! Enjoying local token savings? Support T-Zero with a ⭐ on GitHub.',
                { force: true }
            );
        }
    });

    const compressSelCmd = vscode.commands.registerCommand('tzero.compressSelection', async () => {
        const editor = vscode.window.activeTextEditor;
        if (!editor || editor.selection.isEmpty) {
            vscode.window.showWarningMessage('Please select a code block to compress.');
            return;
        }
        const selectedText = editor.document.getText(editor.selection);
        const ext = path.extname(editor.document.fileName) || '.py';
        try {
            const res = await runTZeroCli(['--pipe', `selection${ext}`], os.tmpdir(), selectedText);
            await vscode.env.clipboard.writeText(res.stdout);
            vscode.window.showInformationMessage('T-Zero compressed AST selection copied to clipboard.');
        } catch (err) {
            vscode.window.showErrorMessage(`T-Zero selection compress failed: ${err.message}`);
        }
    });

    const showTreeCmd = vscode.commands.registerCommand('tzero.showTree', async () => {
        const wsRoot = getWorkspaceRoot();
        if (!wsRoot) {
            vscode.window.showErrorMessage('Please open a workspace folder.');
            return;
        }
        await executeOutputCommand('Context RepoMap', ['--export-repomap', '-', '--dir', wsRoot], wsRoot, 'markdown');
    });

    const auditCmd = vscode.commands.registerCommand('tzero.audit', async () => {
        const wsRoot = getWorkspaceRoot() || '.';
        await executeOutputCommand('Zero-Leak Security Audit', ['--audit', wsRoot], wsRoot);
        await refreshDiagnostics(wsRoot, { interactive: false });
    });

    const envInspectCmd = vscode.commands.registerCommand('tzero.envInspect', async () => {
        if (!isWorkspaceTrusted()) {
            vscode.window.showWarningMessage('T-Zero: EnvCloak inspect is disabled in untrusted workspaces.');
            return;
        }
        const wsRoot = getWorkspaceRoot();
        if (!wsRoot) {
            vscode.window.showErrorMessage('Please open a workspace folder before running EnvCloak inspect.');
            return;
        }
        const activeDoc = vscode.window.activeTextEditor && vscode.window.activeTextEditor.document;
        let targetEnvFile = '.env';
        if (activeDoc && activeDoc.fileName && path.basename(activeDoc.fileName).startsWith('.env')) {
            const rel = path.relative(wsRoot, activeDoc.fileName);
            if (rel && !rel.startsWith('..') && !path.isAbsolute(rel)) {
                targetEnvFile = rel;
            }
        }
        try {
            let inspectRes = await runTZeroCli(['env', 'inspect', '--file', targetEnvFile, '--dir', wsRoot, '--json'], wsRoot);
            let inspectData = core.parseEnvInspectJson(inspectRes.stdout);
            if (!inspectData) {
                inspectRes = await runTZeroCli(['env', 'inspect', '--file', targetEnvFile, '--dir', wsRoot], wsRoot);
            }
            const policyData = await runOptionalJson(['env', 'policy', '--dir', wsRoot], null, core.parseEnvPolicyOutput, wsRoot);
            if (policyData) {
                state.envPolicy = policyData;
            }
            const reportText = inspectData
                ? core.formatEnvInspectReport(inspectData, policyData || state.envPolicy)
                : ((inspectRes.stdout || inspectRes.stderr || '').trim() || 'No EnvCloak output.');

            state.lastCommand = `tzero env inspect --file ${targetEnvFile} --json`;
            state.lastOutput = reportText.slice(0, 4000);
            outputChannel.clear();
            outputChannel.appendLine(`$ ${getExecutablePath()} env inspect --file ${targetEnvFile} --dir ${wsRoot} --json`);
            outputChannel.appendLine(reportText);
            outputChannel.show(true);
            updateUiTelemetry();

            const modeLabel = (policyData || state.envPolicy || {}).mode || 'deny';
            if (inspectData && inspectData.exists) {
                vscode.window.showInformationMessage(
                    `T-Zero EnvCloak (${modeLabel}): ${inspectData.masked_variables}/${inspectData.total_variables} variables masked safely in ${inspectData.path}.`
                );
            } else {
                vscode.window.showInformationMessage(`T-Zero EnvCloak (${modeLabel}): No ${targetEnvFile} file found.`);
            }
        } catch (err) {
            state.lastCommand = 'tzero env inspect --json';
            state.lastOutput = `Error: ${err.message}`;
            updateUiTelemetry();
            vscode.window.showErrorMessage(`T-Zero EnvCloak inspect failed: ${err.message}`);
        }
    });

    const envPolicyCmd = vscode.commands.registerCommand('tzero.envPolicy', async () => {
        if (!isWorkspaceTrusted()) {
            vscode.window.showWarningMessage('T-Zero: EnvCloak policy changes are disabled in untrusted workspaces.');
            return;
        }
        const wsRoot = getWorkspaceRoot();
        if (!wsRoot) {
            vscode.window.showErrorMessage('Please open a workspace folder before setting EnvCloak policy.');
            return;
        }
        const picked = await vscode.window.showQuickPick(
            [
                { label: 'deny', description: 'Hard-block raw .env reads by AI hooks (strictest default)' },
                { label: 'ask', description: 'Prompt user before allowing AI hook .env access' },
                { label: 'cloaked', description: 'Serve only prefix-masked TZREF_... handles' }
            ],
            { placeHolder: 'Select T-Zero EnvCloak .env Access Policy' }
        );
        if (!picked) {
            return;
        }
        try {
            const res = await runTZeroCli(['env', 'policy', '--mode', picked.label, '--dir', wsRoot], wsRoot);
            const parsed = core.parseEnvPolicyOutput(res.stdout) || { mode: picked.label, source: '.tzero.env_policy.json', prefix_len: 6 };
            state.envPolicy = parsed;
            const out = (res.stdout || res.stderr || '').trim() || `Policy set to ${parsed.mode}`;
            state.lastCommand = `tzero env policy --mode ${picked.label}`;
            state.lastOutput = out;
            outputChannel.clear();
            outputChannel.appendLine(`$ ${getExecutablePath()} env policy --mode ${picked.label} --dir ${wsRoot}`);
            outputChannel.appendLine(out);
            outputChannel.show(true);
            updateUiTelemetry();
            vscode.window.showInformationMessage(`T-Zero EnvCloak policy set to '${parsed.mode}'.`);
        } catch (err) {
            vscode.window.showErrorMessage(`T-Zero EnvCloak policy update failed: ${err.message}`);
        }
    });

    const localCiCmd = vscode.commands.registerCommand('tzero.localCi', async () => {
        if (!isWorkspaceTrusted()) {
            vscode.window.showWarningMessage('T-Zero: Local CI execution is disabled in untrusted workspaces.');
            return;
        }
        const wsRoot = getWorkspaceRoot() || '.';
        try {
            let res = await runTZeroCli(['local-ci', '--dir', wsRoot, '--json'], wsRoot);
            let report = core.parseLocalCiJson(res.stdout);
            if (!report) {
                res = await runTZeroCli(['local-ci', '--dir', wsRoot], wsRoot);
                report = core.parseLocalCiJson(res.stdout);
            }
            const formatted = report
                ? core.formatLocalCiReport(report)
                : ((res.stdout || res.stderr || '').trim() || '(no output)');
            state.lastCommand = 'tzero local-ci --json';
            state.lastOutput = formatted.slice(0, 4000);
            outputChannel.clear();
            outputChannel.appendLine(`$ ${getExecutablePath()} local-ci --dir ${wsRoot} --json`);
            outputChannel.appendLine(formatted);
            outputChannel.show(true);
            updateUiTelemetry();

            if (report) {
                const summaryMsg = `T-Zero Local CI: ${report.passed_steps}/${report.total_steps} gates passed (~${Number(report.estimated_actions_minutes_saved).toFixed(1)}m saved).`;
                if (report.passed) {
                    vscode.window.showInformationMessage(summaryMsg);
                } else {
                    vscode.window.showWarningMessage(`${summaryMsg} (${report.failed_steps} failed — see Output channel)`);
                }
            } else {
                vscode.window.showInformationMessage('T-Zero: Local CI run complete (see Output channel).');
            }
        } catch (err) {
            state.lastCommand = 'tzero local-ci --json';
            state.lastOutput = `Error: ${err.message}`;
            updateUiTelemetry();
            vscode.window.showErrorMessage(`T-Zero Local CI failed: ${err.message}`);
        }
    });

    const scanDiagnosticsCmd = vscode.commands.registerCommand('tzero.scanDiagnostics', async () => {
        const wsRoot = getWorkspaceRoot();
        const findings = await refreshDiagnostics(wsRoot, { interactive: true });
        if (isWorkspaceTrusted() && wsRoot) {
            state.lastCommand = 'tzero --audit --format json';
            state.lastOutput = `Problems Pane updated: ${findings.length} diagnostic finding(s) across workspace.`;
            updateUiTelemetry();
            vscode.window.showInformationMessage(`T-Zero Diagnostics: ${findings.length} finding(s) reported in Problems pane.`);
        }
    });

    const openDashCmd = vscode.commands.registerCommand('tzero.openDashboard', () => {
        runInTerminal(['--web']);
    });

    const reviewCmd = vscode.commands.registerCommand('tzero.review', () => {
        const wsRoot = getWorkspaceRoot() || '.';
        runInTerminal(['--review', '--dir', wsRoot]);
    });

    const watchCmd = vscode.commands.registerCommand('tzero.watch', () => {
        const wsRoot = getWorkspaceRoot() || '.';
        runInTerminal(['--watch', wsRoot]);
    });

    const doctorCmd = vscode.commands.registerCommand('tzero.doctor', async () => {
        const wsRoot = getWorkspaceRoot() || '.';
        await executeOutputCommand('Doctor Diagnostics', ['--doctor'], wsRoot);
    });

    const explainCmd = vscode.commands.registerCommand('tzero.explain', async () => {
        const editor = vscode.window.activeTextEditor;
        if (!editor) {
            vscode.window.showWarningMessage('No active editor found for T-Zero Explain.');
            return;
        }
        const filePath = editor.document.fileName;
        await executeOutputCommand('Architectural Passport', ['--explain', filePath, '--format', 'json'], path.dirname(filePath), 'json');
    });

    const debtCmd = vscode.commands.registerCommand('tzero.debt', async () => {
        const wsRoot = getWorkspaceRoot() || '.';
        await executeOutputCommand('Technical Debt Analysis', ['--debt', wsRoot], wsRoot);
    });

    const budgetCmd = vscode.commands.registerCommand('tzero.budget', async () => {
        const wsRoot = getWorkspaceRoot() || '.';
        await executeOutputCommand('Token Budget Optimizer', ['--budget', wsRoot], wsRoot);
    });

    const contractsCmd = vscode.commands.registerCommand('tzero.contracts', async () => {
        const wsRoot = getWorkspaceRoot() || '.';
        await executeOutputCommand('Public API Contract Audit', ['--contracts', 'HEAD~1', '--dir', wsRoot], wsRoot);
    });

    const goldenCmd = vscode.commands.registerCommand('tzero.golden', async () => {
        const wsRoot = getWorkspaceRoot() || '.';
        const action = await vscode.window.showQuickPick(['verify', 'generate', 'update'], {
            placeHolder: 'Select Golden AST Baseline Action'
        });
        if (!action) {
            return;
        }
        await executeOutputCommand(`Golden ${action}`, ['--golden', action, '--dir', wsRoot], wsRoot);
    });

    const mutateCmd = vscode.commands.registerCommand('tzero.mutate', async () => {
        const editor = vscode.window.activeTextEditor;
        if (!editor) {
            vscode.window.showWarningMessage('Open a file to run AST mutation testing.');
            return;
        }
        const filePath = editor.document.fileName;
        await executeOutputCommand('AST Mutation Suite', ['--mutate', filePath], path.dirname(filePath));
    });

    const bridgeCmd = vscode.commands.registerCommand('tzero.bridge', async () => {
        const editor = vscode.window.activeTextEditor;
        if (!editor) {
            vscode.window.showWarningMessage('Open a file to run Polyglot Type Bridge.');
            return;
        }
        const lang = await vscode.window.showQuickPick(['ts', 'rust', 'go', 'kt', 'swift', 'all'], {
            placeHolder: 'Select Target Polyglot Schema Language'
        });
        if (!lang) {
            return;
        }
        const filePath = editor.document.fileName;
        await executeOutputCommand(`Polyglot Bridge (${lang})`, ['--bridge', filePath, '--bridge-lang', lang], path.dirname(filePath), lang === 'ts' ? 'typescript' : 'markdown');
    });

    const mergeHealCmd = vscode.commands.registerCommand('tzero.mergeHeal', async () => {
        const editor = vscode.window.activeTextEditor;
        if (!editor) {
            vscode.window.showWarningMessage('Open a conflicted file to run T-Zero Semantic Merge Healer.');
            return;
        }
        const filePath = editor.document.fileName;
        await executeOutputCommand('Semantic Merge Healer', ['--merge-heal', filePath], path.dirname(filePath));
    });

    const lspCheckCmd = vscode.commands.registerCommand('tzero.lspCheck', async () => {
        const wsRoot = getWorkspaceRoot() || '.';
        await executeOutputCommand('Architecture & Zero-Leak Check', ['--check-arch'], wsRoot);
    });

    const hookInstallCmd = vscode.commands.registerCommand('tzero.hookInstall', async () => {
        const wsRoot = getWorkspaceRoot() || '.';
        await executeOutputCommand('Install Lifecycle Hooks', ['--hook-install', 'all'], wsRoot);
    });

    const federationImpactCmd = vscode.commands.registerCommand('tzero.federationImpact', async () => {
        const wsRoot = getWorkspaceRoot() || '.';
        const sym = await vscode.window.showInputBox({
            prompt: 'Enter symbol name for cross-repo federation impact analysis'
        });
        if (!sym || !sym.trim()) {
            return;
        }
        await executeOutputCommand(
            'Federation Impact',
            ['--federation', 'impact', '--federation-symbol', sym.trim()],
            wsRoot
        );
    });

    const groundingCmd = vscode.commands.registerCommand('tzero.grounding', async () => {
        const wsRoot = getWorkspaceRoot() || '.';
        try {
            const res = await runTZeroCli(['--grounding-contract', '--dir', wsRoot], wsRoot);
            if (res && res.stdout) {
                await vscode.env.clipboard.writeText(res.stdout);
                vscode.window.showInformationMessage('T-Zero: Immutable AST Grounding Contract copied to clipboard! Paste into AI prompt to eliminate hallucinations.');
            }
        } catch (err) {
            vscode.window.showErrorMessage(`T-Zero grounding contract failed: ${err.message}`);
        }
    });

    const packCmd = vscode.commands.registerCommand('tzero.pack', async () => {
        const wsRoot = getWorkspaceRoot() || '.';
        const editor = vscode.window.activeTextEditor;
        const currentFile = (editor && editor.document && editor.document.fileName)
            ? path.relative(wsRoot, editor.document.fileName)
            : '';
        const budgetPick = await vscode.window.showQuickPick(
            ['8000', '16000', '32000', '64000', '128000'],
            { placeHolder: 'Select Token Budget for Packed Context (default: 16000 tokens)' }
        );
        if (!budgetPick) {
            return;
        }
        const budget = parseInt(budgetPick, 10) || 16000;
        const args = ['--pack', String(budget), '--dir', wsRoot];
        if (currentFile && !currentFile.startsWith('..')) {
            args.push('--focus', currentFile);
        }
        await executeOutputCommand(`Packed Context (${budget} tokens)`, args, wsRoot, 'markdown');
    });

    const armorCmd = vscode.commands.registerCommand('tzero.armor', async () => {
        const wsRoot = getWorkspaceRoot() || '.';
        const editor = vscode.window.activeTextEditor;
        const targetPath = (editor && editor.document && editor.document.fileName) ? editor.document.fileName : wsRoot;
        await executeOutputCommand('Anti-REA 180-Tier Armor', ['--armor', targetPath], wsRoot, 'markdown');
    });

    const auditReaCmd = vscode.commands.registerCommand('tzero.auditRea', async () => {
        const wsRoot = getWorkspaceRoot() || '.';
        const editor = vscode.window.activeTextEditor;
        const targetPath = (editor && editor.document && editor.document.fileName) ? editor.document.fileName : wsRoot;
        await executeOutputCommand('Anti-REA Resistance Audit', ['--audit-rea', targetPath], wsRoot, 'json');
    });

    const agencyCmd = vscode.commands.registerCommand('tzero.agency', async () => {
        const wsRoot = getWorkspaceRoot() || '.';
        await executeOutputCommand('Agency 640-Blueprint PR Review', ['agency', 'pr-review', '--dir', wsRoot], wsRoot, 'markdown');
    });

    const hypervisorCmd = vscode.commands.registerCommand('tzero.hypervisor', async () => {
        const wsRoot = getWorkspaceRoot() || '.';
        await executeOutputCommand('Swarm Hypervisor & VRAM Status', ['hypervisor', 'status', '--dir', wsRoot, '--json'], wsRoot, 'json');
    });

    const copyContractCmd = vscode.commands.registerCommand('tzero.copySymbolContract', async (filePath, lineNum) => {
        const doc = vscode.workspace.textDocuments.find((d) => d.fileName === filePath)
            || (vscode.window.activeTextEditor && vscode.window.activeTextEditor.document);
        const text = doc ? doc.getText() : '';
        let explainSymbols = explainCache.get(filePath) || null;
        if (!explainSymbols && filePath) {
            try {
                const res = await runTZeroCli(['--explain', filePath, '--format', 'json'], path.dirname(filePath));
                const parsed = JSON.parse(res.stdout);
                if (parsed && Array.isArray(parsed.symbols)) {
                    explainSymbols = parsed.symbols;
                    explainCache.set(filePath, explainSymbols);
                }
            } catch (_) {
                explainSymbols = null;
            }
        }
        const contract = core.buildSymbolContract(text, lineNum, explainSymbols);
        await vscode.env.clipboard.writeText(contract);
        vscode.window.showInformationMessage('Copied symbol AST contract to clipboard.');
    });

    const codeLensProvider = {
        onDidChangeCodeLenses: codeLensEmitter.event,
        provideCodeLenses(document) {
            const symbols = core.computeCodeLensMetrics(document.getText(), document.languageId);
            const lenses = [];
            for (const sym of symbols) {
                const range = new vscode.Range(sym.line, 0, sym.line, 0);
                lenses.push(new vscode.CodeLens(range, {
                    title: `⚡ ~${sym.rawTokens} tok → ${sym.signatureTokens} sig (${sym.savingsPct}% saved)`,
                    tooltip: `Block spans ${sym.linesCount} lines (L${sym.line + 1}-L${sym.endLine + 1}).`,
                    command: ''
                }));
                lenses.push(new vscode.CodeLens(range, {
                    title: '📋 Copy AST Contract',
                    tooltip: `Copy pruned AST contract for ${sym.name}`,
                    command: 'tzero.copySymbolContract',
                    arguments: [document.fileName, sym.line]
                }));
            }
            return lenses;
        }
    };

    const selector = [
        { language: 'python', scheme: 'file' },
        { language: 'typescript', scheme: 'file' },
        { language: 'javascript', scheme: 'file' },
        { language: 'typescriptreact', scheme: 'file' },
        { language: 'javascriptreact', scheme: 'file' },
        { language: 'rust', scheme: 'file' },
        { language: 'go', scheme: 'file' },
        { language: 'java', scheme: 'file' },
        { language: 'csharp', scheme: 'file' },
        { language: 'cpp', scheme: 'file' },
        { language: 'c', scheme: 'file' }
    ];

    context.subscriptions.push(
        outputChannel,
        diagnosticCollection,
        codeLensEmitter,
        statusBar,
        tierBadge,
        ...(typeof vscode.workspace.onDidChangeConfiguration === 'function'
            ? [vscode.workspace.onDidChangeConfiguration((e) => {
                if (e.affectsConfiguration('tzero.licenseKey')) {
                    updateTierBadge(Boolean((getConfig().get('licenseKey') || '').trim()), '');
                }
            })]
            : []),
        vscode.window.registerWebviewViewProvider('tzero.cockpitView', sidebarProvider),
        vscode.languages.registerCodeLensProvider(selector, codeLensProvider),
        vscode.window.onDidChangeActiveTextEditor((editor) => updateActiveEditorMetrics(editor)),
        vscode.workspace.onDidOpenTextDocument((doc) => {
            scheduleDiagnosticsRefresh(doc);
        }),
        vscode.workspace.onDidSaveTextDocument((doc) => {
            explainCache.delete(doc.fileName);
            codeLensEmitter.fire();
            refreshWorkspaceMetrics();
            scheduleDiagnosticsRefresh(doc);
        }),
        { dispose: () => { if (diagTimer) { clearTimeout(diagTimer); diagTimer = null; } } },
        refreshMetricsCmd,
        openMenuCmd,
        starCmd,
        sponsorCmd,
        upgradeProCmd,
        enterpriseCmd,
        initCmd,
        compressFileCmd,
        compressSelCmd,
        showTreeCmd,
        auditCmd,
        envInspectCmd,
        envPolicyCmd,
        localCiCmd,
        scanDiagnosticsCmd,
        openDashCmd,
        reviewCmd,
        watchCmd,
        doctorCmd,
        explainCmd,
        debtCmd,
        budgetCmd,
        contractsCmd,
        goldenCmd,
        mutateCmd,
        bridgeCmd,
        mergeHealCmd,
        lspCheckCmd,
        hookInstallCmd,
        federationImpactCmd,
        groundingCmd,
        packCmd,
        armorCmd,
        auditReaCmd,
        agencyCmd,
        hypervisorCmd,
        copyContractCmd
    );

    updateActiveEditorMetrics(vscode.window.activeTextEditor);
    refreshWorkspaceMetrics();
    scheduleDiagnosticsRefresh();

    if (getConfig().get('autoInitOnOpen') && isWorkspaceTrusted()) {
        const wsRoot = getWorkspaceRoot();
        if (wsRoot && !fs.existsSync(path.join(wsRoot, '.tzero')) && !fs.existsSync(path.join(wsRoot, '.mcp.json'))) {
            runTZeroCli(['--init', 'all'], wsRoot).then(() => refreshWorkspaceMetrics()).catch(() => {});
        }
    }

    // Polite launch counter & non-intrusive GitHub Star prompt (never hijacks browser on install)
    const nextLaunches = (context.globalState.get('tzero.launchCount_v12', 0)) + 1;
    context.globalState.update('tzero.launchCount_v12', nextLaunches);
    const starTimer = setTimeout(() => {
        maybePromptForStar(
            '⚡ T-Zero v12.4.4 is active! Cut AI context tokens by up to 95% locally. Enjoying T-Zero? Support us with a ⭐ on GitHub.'
        );
    }, 5000);
    context.subscriptions.push({ dispose: () => clearTimeout(starTimer) });
}

function deactivate() {}

module.exports = {
    activate,
    deactivate
};
