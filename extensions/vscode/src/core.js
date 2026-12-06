// SPDX-License-Identifier: AGPL-3.0-only
// Copyright (c) 2026 Toprak Ahmet Aydoğmuş
// Additional terms under AGPL-3.0 section 7: see NOTICE in the distribution
// or https://github.com/toprakahmetaydogmus/TZeroAlgorithm/blob/main/NOTICE.

'use strict';

const path = require('node:path');
const crypto = require('node:crypto');

/**
 * Pure, VS Code-independent helper core for T-Zero VS Code / Cursor Extension.
 */

function resolveExecutable(configuredPath) {
    if (typeof configuredPath === 'string' && configuredPath.trim().length > 0) {
        return configuredPath.trim();
    }
    return 'tzero';
}

function quoteTerminalArg(arg, platform) {
    const plat = platform || process.platform;
    const raw = String(arg === undefined || arg === null ? '' : arg);
    if (plat === 'win32') {
        return `'${raw.replace(/'/g, "''")}'`;
    }
    return `'${raw.replace(/'/g, "'\\''")}'`;
}

function buildTerminalCommand(executable, args, platform) {
    const plat = platform || process.platform;
    const command = [executable, ...args].map((arg) => quoteTerminalArg(arg, plat)).join(' ');
    return plat === 'win32' ? `& ${command}` : command;
}

function estimateTokenCount(text) {
    if (!text || typeof text !== 'string') {
        return 0;
    }
    return Math.max(1, Math.ceil(text.length / 4));
}

function extractJsonObject(stdout) {
    if (!stdout || typeof stdout !== 'string') {
        return null;
    }
    const startIdx = stdout.indexOf('{');
    const endIdx = stdout.lastIndexOf('}');
    if (startIdx === -1 || endIdx <= startIdx) {
        return null;
    }
    try {
        const parsed = JSON.parse(stdout.slice(startIdx, endIdx + 1));
        return parsed && typeof parsed === 'object' && !Array.isArray(parsed) ? parsed : null;
    } catch (_) {
        return null;
    }
}

function parseScanJson(stdout) {
    const parsed = extractJsonObject(stdout);
    if (!parsed || typeof parsed.total_files !== 'number') {
        return null;
    }
    return parsed;
}

function formatCompactTokens(tokens) {
    const n = Number(tokens) || 0;
    if (n >= 1000000) {
        return `${(n / 1000000).toFixed(1)}M`;
    }
    if (n >= 1000) {
        return `${(n / 1000).toFixed(1)}k`;
    }
    return `${n}`;
}

function formatStatusBar(scanMetrics, activeFileStats) {
    if (!scanMetrics || typeof scanMetrics.savings_pct !== 'number') {
        const fileNote = activeFileStats && activeFileStats.fileName
            ? ` | ${activeFileStats.fileName} (${activeFileStats.symbolCount || 0} symbols)`
            : '';
        return {
            text: '$(zap) T-Zero: Scan Workspace',
            tooltip: `Click to open T-Zero Command Center or refresh live AST telemetry${fileNote}`
        };
    }

    const pct = Number(scanMetrics.savings_pct).toFixed(1);
    const pruned = formatCompactTokens(scanMetrics.pruned_tokens);
    const raw = formatCompactTokens(scanMetrics.raw_tokens);
    const fileDetail = activeFileStats && activeFileStats.fileName
        ? `\nActive File: ${activeFileStats.fileName} (${activeFileStats.symbolCount || 0} symbols)`
        : '';

    return {
        text: `$(zap) T-Zero: ${pct}% Saved`,
        tooltip: [
            `Workspace: ${scanMetrics.total_files || 0} files`,
            `AST Budget: ~${pruned} vs ${raw} raw tokens (${pct}% saved)${fileDetail}`,
            'Click for Command Center'
        ].join('\n')
    };
}

const DECL_PATTERN = /^\s*(?:export\s+(?:default\s+|async\s+)?)?(?:public\s+|private\s+|protected\s+|static\s+|abstract\s+|async\s+|pub(?:\([^)]*\))?\s+)*(?:class|interface|struct|enum|trait|impl|fn|func|function|def|contract|type)\s+([A-Za-z_][A-Za-z0-9_]*)/;

function isIndentLanguage(languageId) {
    return ['python', 'ruby', 'coffeescript'].includes(String(languageId || '').toLowerCase());
}

function findSymbolEndLine(lines, startLine, useIndent) {
    const startText = lines[startLine] || '';
    if (useIndent) {
        const baseIndent = startText.length - startText.trimStart().length;
        let lastBodyLine = startLine;
        for (let j = startLine + 1; j < lines.length; j++) {
            const cur = lines[j];
            if (!cur.trim()) {
                continue;
            }
            const curIndent = cur.length - cur.trimStart().length;
            if (curIndent <= baseIndent) {
                return lastBodyLine;
            }
            lastBodyLine = j;
        }
        return Math.max(startLine, lastBodyLine);
    }

    let depth = 0;
    let opened = false;
    let inBlockComment = false;
    for (let j = startLine; j < lines.length; j++) {
        const line = lines[j];
        let quoteChar = null;
        for (let k = 0; k < line.length; k++) {
            const ch = line[k];
            const next = line[k + 1];
            if (inBlockComment) {
                if (ch === '*' && next === '/') {
                    inBlockComment = false;
                    k++;
                }
                continue;
            }
            if (quoteChar) {
                if (ch === '\\') {
                    k++;
                    continue;
                }
                if (ch === quoteChar) {
                    quoteChar = null;
                }
                continue;
            }
            if (ch === '/' && next === '/') {
                break;
            }
            if (ch === '/' && next === '*') {
                inBlockComment = true;
                k++;
                continue;
            }
            if (ch === '"' || ch === "'" || ch === '`') {
                quoteChar = ch;
                continue;
            }
            if (ch === '{') {
                depth++;
                opened = true;
            } else if (ch === '}') {
                depth--;
                if (opened && depth <= 0) {
                    return j;
                }
            }
        }
    }
    return Math.min(lines.length - 1, startLine + 10);
}

function computeCodeLensMetrics(text, languageId) {
    if (!text || typeof text !== 'string') {
        return [];
    }
    const lines = text.split(/\r?\n/);
    const useIndent = isIndentLanguage(languageId);
    const results = [];

    for (let i = 0; i < lines.length; i++) {
        const line = lines[i];
        const m = line.match(DECL_PATTERN);
        if (!m) {
            continue;
        }
        const name = m[1];
        const endLine = findSymbolEndLine(lines, i, useIndent);
        const blockText = lines.slice(i, endLine + 1).join('\n');
        const sigText = line.trim();
        const rawTokens = estimateTokenCount(blockText);
        const signatureTokens = estimateTokenCount(sigText);
        const savingsPct = rawTokens > 0
            ? Math.max(0, Math.round((1 - signatureTokens / rawTokens) * 100))
            : 0;

        results.push({
            line: i,
            endLine,
            linesCount: Math.max(1, endLine - i + 1),
            name,
            rawTokens,
            signatureTokens,
            savingsPct,
            contract: sigText
        });
    }
    return results;
}

function buildSymbolContract(text, lineNum, explainSymbols) {
    const targetOneBased = Number(lineNum) + 1;
    if (Array.isArray(explainSymbols) && explainSymbols.length > 0) {
        const exact = explainSymbols.find((s) => Number(s.lineno) === targetOneBased)
            || explainSymbols.find((s) => Math.abs(Number(s.lineno) - targetOneBased) <= 2);
        if (exact && Array.isArray(exact.signatures) && exact.signatures.length > 0) {
            const docComment = exact.docstring ? `// ${exact.docstring}\n` : '';
            return `${docComment}${exact.signatures.join('\n')}`;
        }
    }

    if (!text || typeof text !== 'string') {
        return '';
    }
    const lines = text.split(/\r?\n/);
    const start = Math.max(0, Math.min(lines.length - 1, Number(lineNum) || 0));
    const collected = [];
    for (let i = start; i < Math.min(lines.length, start + 12); i++) {
        const trimmed = lines[i].trimEnd();
        collected.push(trimmed);
        if (trimmed.includes('{') || trimmed.endsWith(':') || trimmed.endsWith(';')) {
            break;
        }
    }
    return `// AST Contract\n${collected.join('\n')}`;
}

function escapeHtml(str) {
    return String(str || '')
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;')
        .replace(/'/g, '&#39;');
}

function formatUsd(amount) {
    const n = Number(amount) || 0;
    if (n === 0) {
        return '$0.00';
    }
    if (Math.abs(n) > 0 && Math.abs(n) < 0.01) {
        return `$${n.toFixed(4)}`;
    }
    return `$${n.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
}

function parseEnvInspectJson(stdout) {
    const parsed = extractJsonObject(stdout);
    if (!parsed || (typeof parsed.exists !== 'boolean' && !Array.isArray(parsed.variables))) {
        return null;
    }
    const variables = Array.isArray(parsed.variables)
        ? parsed.variables.map((v) => ({
            name: String((v && v.name) || ''),
            provider: String((v && v.provider) || 'unknown'),
            label: String((v && v.label) || ''),
            ref: String((v && v.ref) || ''),
            masked_value: String((v && v.masked_value) || '[REDACTED]')
        }))
        : [];
    return {
        exists: Boolean(parsed.exists),
        path: String(parsed.path || '.env'),
        cloaked_text: String(parsed.cloaked_text || ''),
        variables,
        total_variables: Number(parsed.total_variables !== undefined ? parsed.total_variables : variables.length) || 0,
        masked_variables: Number(parsed.masked_variables !== undefined ? parsed.masked_variables : variables.filter((v) => Boolean(v.ref)).length) || 0
    };
}

function parseEnvPolicyOutput(stdout) {
    if (!stdout || typeof stdout !== 'string') {
        return null;
    }
    const parsed = extractJsonObject(stdout);
    if (parsed && typeof parsed.mode === 'string') {
        return {
            mode: parsed.mode.toLowerCase(),
            source: String(parsed.source || '.tzero.env_policy.json'),
            prefix_len: Number(parsed.prefix_len !== undefined ? parsed.prefix_len : 6)
        };
    }
    const m = stdout.match(/Policy set to ['"]?(deny|ask|cloaked)['"]?/i);
    if (m) {
        return {
            mode: m[1].toLowerCase(),
            source: '.tzero.env_policy.json',
            prefix_len: 6
        };
    }
    return null;
}

function formatEnvInspectReport(inspectData, policyData) {
    const policyMode = policyData && policyData.mode ? policyData.mode : 'deny';
    const policySource = policyData && policyData.source ? ` (${policyData.source})` : '';
    const lines = [
        '=== T-Zero EnvCloak Masked Inspector (Zero-Leak) ===',
        `Protection Policy : ${policyMode}${policySource}`
    ];

    if (!inspectData) {
        lines.push('EnvCloak status unavailable.');
        return lines.join('\n');
    }

    lines.push(`Target File       : ${inspectData.path} (${inspectData.exists ? 'found' : 'not found'})`);
    lines.push(`Masked Variables  : ${inspectData.masked_variables}/${inspectData.total_variables}`);

    if (!inspectData.exists) {
        lines.push('\nNo .env file found in workspace. Raw secrets are never read or exposed.');
        return lines.join('\n');
    }

    if (!inspectData.variables || inspectData.variables.length === 0) {
        lines.push('\nNo variables found in env file.');
        return lines.join('\n');
    }

    lines.push('\nVariables (raw values never exposed):');
    for (const v of inspectData.variables) {
        const refTag = v.ref ? v.ref : 'PUBLIC';
        lines.push(`- ${v.name} | provider=${v.provider} | ref=${refTag} | ${v.masked_value}`);
    }
    return lines.join('\n');
}

function parseLocalCiJson(stdout) {
    const parsed = extractJsonObject(stdout);
    if (!parsed || typeof parsed.passed !== 'boolean' || !Array.isArray(parsed.steps)) {
        return null;
    }
    return {
        workspace: String(parsed.workspace || '.'),
        passed: Boolean(parsed.passed),
        total_steps: Number(parsed.total_steps !== undefined ? parsed.total_steps : parsed.steps.length) || 0,
        passed_steps: Number(parsed.passed_steps || 0),
        failed_steps: Number(parsed.failed_steps || 0),
        total_duration: Number(parsed.total_duration || 0),
        estimated_actions_minutes_saved: Number(parsed.estimated_actions_minutes_saved || 0),
        steps: parsed.steps.map((s) => ({
            name: String((s && s.name) || 'Gate'),
            description: String((s && s.description) || ''),
            passed: Boolean(s && s.passed),
            duration: Number((s && s.duration) || 0),
            output: String((s && s.output) || ''),
            error: String((s && s.error) || '')
        }))
    };
}

function formatLocalCiReport(report) {
    if (!report) {
        return 'Local CI report unavailable.';
    }
    const status = report.passed ? 'PASSED' : 'FAILED';
    const lines = [
        `=== T-Zero Local CI & Pre-Push Verification [${status}] ===`,
        `Workspace : ${report.workspace}`,
        `Gates     : ${report.passed_steps}/${report.total_steps} passed (${report.failed_steps} failed)`,
        `Duration  : ${Number(report.total_duration).toFixed(2)}s | CI Minutes Saved: ~${Number(report.estimated_actions_minutes_saved).toFixed(1)}m`,
        ''
    ];
    for (const step of report.steps) {
        const tag = step.passed ? '[PASS]' : '[FAIL]';
        lines.push(`${tag} ${step.name} (${Number(step.duration).toFixed(2)}s)`);
        if (step.output) {
            lines.push(`       ${step.output}`);
        }
        if (step.error) {
            lines.push(`       Error: ${step.error}`);
        }
    }
    return lines.join('\n');
}

function normalizeDiagnosticSeverity(rawSeverity) {
    const sev = String(rawSeverity || 'info').trim().toUpperCase();
    if (sev === 'CRITICAL' || sev === 'ERROR' || sev === 'HIGH') {
        return 'error';
    }
    if (sev === 'WARNING' || sev === 'WARN' || sev === 'MEDIUM') {
        return 'warning';
    }
    return 'info';
}

function resolveFindingFilePath(rawFile, workspaceRoot) {
    if (!rawFile || typeof rawFile !== 'string') {
        return '';
    }
    let cleaned = rawFile.trim();
    if (cleaned.startsWith('file:///')) {
        cleaned = decodeURIComponent(cleaned.slice(process.platform === 'win32' ? 8 : 7));
    } else if (cleaned.startsWith('file://')) {
        cleaned = decodeURIComponent(cleaned.slice(7));
    }
    if (workspaceRoot && !path.isAbsolute(cleaned)) {
        return path.resolve(workspaceRoot, cleaned);
    }
    return cleaned;
}

function parseAuditDiagnostics(stdout, workspaceRoot) {
    const parsed = extractJsonObject(stdout);
    if (!parsed) {
        return [];
    }
    const diagnostics = [];

    const pushDiag = (rawFile, lineOneBased, colOneBased, endLineOneBased, endColOneBased, severity, message, rule) => {
        const file = resolveFindingFilePath(rawFile, workspaceRoot);
        if (!file) {
            return;
        }
        const line = Math.max(0, (Number(lineOneBased) || 1) - 1);
        const col = Math.max(0, (Number(colOneBased) || 1) - 1);
        const endLine = Math.max(line, (Number(endLineOneBased || lineOneBased) || 1) - 1);
        const endCol = endColOneBased ? Math.max(col, Number(endColOneBased) - 1) : col + 80;
        diagnostics.push({
            file,
            line,
            col,
            endLine,
            endCol,
            severity: normalizeDiagnosticSeverity(severity),
            message: String(message || 'T-Zero audit finding'),
            rule: String(rule || 'TZeroAudit'),
            source: 'tzero'
        });
    };

    if (Array.isArray(parsed.issues)) {
        for (const item of parsed.issues) {
            if (!item || typeof item !== 'object') {
                continue;
            }
            pushDiag(
                item.file || item.path,
                item.line,
                item.column || item.col,
                item.end_line || item.line,
                item.end_column || item.end_col,
                item.severity,
                item.message || item.msg,
                item.rule || item.ref || 'AST-Audit'
            );
        }
    }

    if (Array.isArray(parsed.runs)) {
        for (const run of parsed.runs) {
            const results = run && Array.isArray(run.results) ? run.results : [];
            for (const res of results) {
                if (!res || typeof res !== 'object') {
                    continue;
                }
                const loc = Array.isArray(res.locations) && res.locations[0] ? res.locations[0].physicalLocation : null;
                const uri = loc && loc.artifactLocation ? loc.artifactLocation.uri : '';
                const region = loc && loc.region ? loc.region : {};
                const msgText = res.message && typeof res.message === 'object' ? res.message.text : res.message;
                pushDiag(
                    uri,
                    region.startLine,
                    region.startColumn,
                    region.endLine,
                    region.endColumn,
                    res.level,
                    msgText,
                    res.ruleId || 'TZeroSARIF'
                );
            }
        }
    }

    const secList = Array.isArray(parsed.violations)
        ? parsed.violations
        : (Array.isArray(parsed.findings) ? parsed.findings : []);
    for (const item of secList) {
        if (!item || typeof item !== 'object') {
            continue;
        }
        pushDiag(
            item.file || item.path,
            item.line || item.lineno,
            item.column || item.col,
            item.end_line || item.line || item.lineno,
            item.end_column,
            item.severity || 'CRITICAL',
            item.message || item.description || item.pattern || 'Hardcoded secret / security finding',
            item.rule || item.pattern || 'ZeroLeak'
        );
    }

    return diagnostics;
}

function parseTelemetryJson(stdout) {
    const parsed = extractJsonObject(stdout);
    if (!parsed) {
        return null;
    }
    if (
        typeof parsed.runs !== 'number'
        && typeof parsed.saved_tokens !== 'number'
        && typeof parsed.usd_saved !== 'number'
    ) {
        return null;
    }
    return {
        days: Number(parsed.days || 30),
        runs: Number(parsed.runs || 0),
        raw_tokens: Number(parsed.raw_tokens || 0),
        pruned_tokens: Number(parsed.pruned_tokens || 0),
        saved_tokens: Number(parsed.saved_tokens || 0),
        reduction_pct: Number(parsed.reduction_pct || 0),
        usd_saved: Number(parsed.usd_saved || 0),
        by_command: Array.isArray(parsed.by_command) ? parsed.by_command : []
    };
}

function parseCostJson(stdout) {
    const parsed = extractJsonObject(stdout);
    if (!parsed) {
        return null;
    }
    if (!Array.isArray(parsed.comparisons) && typeof parsed.tokens_saved !== 'number') {
        return null;
    }
    return {
        total_files: Number(parsed.total_files || 0),
        raw_tokens: Number(parsed.raw_tokens || 0),
        tzero_pruned_tokens: Number(parsed.tzero_pruned_tokens || 0),
        tokens_saved: Number(parsed.tokens_saved || 0),
        reduction_pct: Number(parsed.reduction_pct || 0),
        comparisons: Array.isArray(parsed.comparisons) ? parsed.comparisons : []
    };
}

const SIDEBAR_ACTIONS = Object.freeze([
    { id: 'tzero.refreshMetrics', label: 'Refresh Telemetry & ROI' },
    { id: 'tzero.init', label: 'Initialize Workspace (--init)' },
    { id: 'tzero.envInspect', label: 'EnvCloak Inspect (.env Masked)' },
    { id: 'tzero.envPolicy', label: 'EnvCloak Policy (deny / ask / cloaked)' },
    { id: 'tzero.localCi', label: 'Run Local CI Gate (local-ci)' },
    { id: 'tzero.scanDiagnostics', label: 'Refresh Problems Diagnostics' },
    { id: 'tzero.showTree', label: 'Export RepoMap Tree' },
    { id: 'tzero.audit', label: 'Zero-Leak Secret Audit' },
    { id: 'tzero.explain', label: 'Explain Active File' },
    { id: 'tzero.debt', label: 'Tech Debt & Health (--debt)' },
    { id: 'tzero.budget', label: 'Budget Optimizer (--budget)' },
    { id: 'tzero.contracts', label: 'API Contracts (--contracts)' },
    { id: 'tzero.golden', label: 'Golden Verify (--golden)' },
    { id: 'tzero.mutate', label: 'AST Mutation Test (--mutate)' },
    { id: 'tzero.bridge', label: 'Polyglot Bridge (--bridge)' },
    { id: 'tzero.mergeHeal', label: 'Merge Healer (--merge-heal)' },
    { id: 'tzero.lspCheck', label: 'Arch & Zero-Leak Check (--check-arch)' },
    { id: 'tzero.grounding', label: 'Copy Grounding Contract (--grounding)' },
    { id: 'tzero.pack', label: 'Pack Repo to Budget (--pack)' },
    { id: 'tzero.hookInstall', label: 'Install AI Hooks (--hook-install all)' },
    { id: 'tzero.federationImpact', label: 'Federation Impact (--federation)' },
    { id: 'tzero.auditRea', label: 'Anti-REA Resistance Audit (--audit-rea)' },
    { id: 'tzero.armor', label: 'Apply 180-Tier Anti-REA Armor (--armor)' },
    { id: 'tzero.agency', label: 'Agency 640 Blueprints & PR Review' },
    { id: 'tzero.hypervisor', label: 'Swarm Hypervisor & VRAM Scheduler' },
    { id: 'tzero.openDashboard', label: 'Launch Web Dashboard' }
]);

const ALLOWED_SIDEBAR_COMMANDS = new Set(SIDEBAR_ACTIONS.map((a) => a.id));

function dispatchSidebarMessage(msg, executeCommandFn) {
    if (!msg || typeof msg !== 'object' || msg.type !== 'runCommand' || typeof msg.command !== 'string') {
        return false;
    }
    if (!ALLOWED_SIDEBAR_COMMANDS.has(msg.command)) {
        return false;
    }
    executeCommandFn(msg.command);
    return true;
}

function selectPrimaryCostComparison(cost) {
    if (!cost || !Array.isArray(cost.comparisons) || cost.comparisons.length === 0) {
        return null;
    }
    return cost.comparisons.find((c) => /sonnet/i.test(String(c.model || ''))) || cost.comparisons[0];
}

function buildSidebarHtml(state) {
    const s = state || {};
    const m = s.metrics || {};
    const tel = s.telemetry || null;
    const cost = s.cost || null;
    const primaryComp = selectPrimaryCostComparison(cost);
    const totalFiles = m.total_files !== undefined ? m.total_files : '-';
    const rawTok = m.raw_tokens !== undefined ? formatCompactTokens(m.raw_tokens) : '-';
    const prunedTok = m.pruned_tokens !== undefined ? formatCompactTokens(m.pruned_tokens) : '-';
    const savingsPct = m.savings_pct !== undefined ? `${Number(m.savings_pct).toFixed(1)}%` : 'Ready';
    const recordedUsd = tel ? formatUsd(tel.usd_saved) : '$0.00';
    const recordedRuns = tel ? String(tel.runs) : '0';
    const monthlyRoi = primaryComp ? `${formatUsd(primaryComp.monthly_team_savings_usd)}/mo` : '-';
    const perQueryRoi = primaryComp ? `${formatUsd(primaryComp.savings_per_query)}/q` : '-';
    const envPolicy = s.envPolicy && s.envPolicy.mode ? String(s.envPolicy.mode) : 'deny';
    let roiNote = 'Click Refresh Telemetry & ROI to load live savings.';
    if (tel && tel.runs > 0) {
        roiNote = `${formatCompactTokens(tel.saved_tokens)} tokens saved across ${tel.runs} local runs (${Number(tel.reduction_pct).toFixed(1)}%).`;
    } else if (primaryComp) {
        roiNote = `Benchmark (${primaryComp.model}): ${Number(cost.reduction_pct || 0).toFixed(1)}% token reduction.`;
    }
    const topCommandsHtml = tel && Array.isArray(tel.by_command) && tel.by_command.length > 0
        ? `<div class="roi-list">${tel.by_command.slice(0, 4).map((item) => (
            `<div class="roi-row"><code>${escapeHtml(item.command)}</code><span>${escapeHtml(formatCompactTokens(item.saved_tokens))} tok (${escapeHtml(formatUsd(item.usd_saved))})</span></div>`
        )).join('')}</div>`
        : '';
    const lastCmd = escapeHtml(s.lastCommand || 'None');
    const lastOut = escapeHtml(s.lastOutput || 'Click Refresh Telemetry to scan this workspace.');
    const nonce = crypto.randomBytes(16).toString('hex');

    const buttonsHtml = SIDEBAR_ACTIONS
        .map((a) => `<button class="cmd-btn" data-cmd="${escapeHtml(a.id)}">${escapeHtml(a.label)}</button>`)
        .join('\n                ');

    return `<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8" />
    <meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'nonce-${nonce}'; script-src 'nonce-${nonce}';" />
    <meta name="viewport" content="width=device-width, initial-scale=1.0" />
    <style nonce="${nonce}">
        body {
            font-family: var(--vscode-font-family);
            color: var(--vscode-foreground);
            background: var(--vscode-sideBar-background, var(--vscode-editor-background));
            padding: 10px;
            font-size: 12px;
        }
        .card {
            border: 1px solid var(--vscode-panel-border, #333);
            border-radius: 6px;
            padding: 10px;
            margin-bottom: 10px;
            background: var(--vscode-editorWidget-background, rgba(128,128,128,0.08));
        }
        .kpi-grid {
            display: grid;
            grid-template-columns: 1fr 1fr;
            gap: 8px;
            margin-top: 6px;
        }
        .kpi {
            padding: 6px;
            border-radius: 4px;
            background: var(--vscode-input-background, rgba(0,0,0,0.2));
        }
        .kpi-label { font-size: 10px; opacity: 0.75; }
        .kpi-val { font-size: 14px; font-weight: 700; margin-top: 2px; }
        .meta-line { font-size: 11px; opacity: 0.85; margin-top: 6px; }
        .roi-list { margin-top: 6px; display: flex; flex-direction: column; gap: 3px; }
        .roi-row { display: flex; justify-content: space-between; font-size: 11px; opacity: 0.9; }
        .actions { display: flex; flex-direction: column; gap: 6px; }
        .cmd-btn {
            background: var(--vscode-button-background);
            color: var(--vscode-button-foreground);
            border: none;
            padding: 6px 10px;
            border-radius: 4px;
            cursor: pointer;
            text-align: left;
            font-size: 12px;
        }
        .cmd-btn:hover { background: var(--vscode-button-hoverBackground); }
        pre {
            white-space: pre-wrap;
            word-break: break-word;
            font-family: var(--vscode-editor-font-family, monospace);
            font-size: 11px;
            background: var(--vscode-input-background, rgba(0,0,0,0.2));
            padding: 8px;
            border-radius: 4px;
            max-height: 200px;
            overflow-y: auto;
        }
    </style>
</head>
<body>
    <div class="card">
        <strong>T-Zero AST Telemetry</strong>
        <div class="kpi-grid">
            <div class="kpi"><div class="kpi-label">AST Reduction</div><div class="kpi-val">${escapeHtml(savingsPct)}</div></div>
            <div class="kpi"><div class="kpi-label">Tracked Files</div><div class="kpi-val">${escapeHtml(String(totalFiles))}</div></div>
            <div class="kpi"><div class="kpi-label">Pruned Tokens</div><div class="kpi-val">${escapeHtml(prunedTok)}</div></div>
            <div class="kpi"><div class="kpi-label">Raw Tokens</div><div class="kpi-val">${escapeHtml(rawTok)}</div></div>
        </div>
    </div>
    <div class="card">
        <strong>Live Telemetry &amp; ROI ($)</strong>
        <div class="kpi-grid">
            <div class="kpi"><div class="kpi-label">Recorded Saved ($)</div><div class="kpi-val">${escapeHtml(recordedUsd)}</div></div>
            <div class="kpi"><div class="kpi-label">Telemetry Runs</div><div class="kpi-val">${escapeHtml(recordedRuns)}</div></div>
            <div class="kpi"><div class="kpi-label">Est. Monthly ROI</div><div class="kpi-val">${escapeHtml(monthlyRoi)}</div></div>
            <div class="kpi"><div class="kpi-label">Saved / Query</div><div class="kpi-val">${escapeHtml(perQueryRoi)}</div></div>
        </div>
        <div class="meta-line">${escapeHtml(roiNote)}</div>
        ${topCommandsHtml}
        <div class="meta-line">EnvCloak Policy: <code>${escapeHtml(envPolicy)}</code></div>
    </div>
    <div class="card">
        <strong>Command Dispatch</strong>
        <div class="actions" style="margin-top:8px;">
                ${buttonsHtml}
        </div>
    </div>
    <div class="card">
        <div><strong>Last Run:</strong> <code>${lastCmd}</code></div>
        <pre>${lastOut}</pre>
    </div>
    <script nonce="${nonce}">
        const vscode = acquireVsCodeApi();
        document.querySelectorAll('.cmd-btn').forEach((btn) => {
            btn.addEventListener('click', () => {
                vscode.postMessage({ type: 'runCommand', command: btn.getAttribute('data-cmd') });
            });
        });
    </script>
</body>
</html>`;
}

module.exports = {
    SIDEBAR_ACTIONS,
    ALLOWED_SIDEBAR_COMMANDS,
    dispatchSidebarMessage,
    resolveExecutable,
    quoteTerminalArg,
    buildTerminalCommand,
    estimateTokenCount,
    extractJsonObject,
    parseScanJson,
    parseEnvInspectJson,
    parseEnvPolicyOutput,
    formatEnvInspectReport,
    parseLocalCiJson,
    formatLocalCiReport,
    parseAuditDiagnostics,
    parseTelemetryJson,
    parseCostJson,
    formatUsd,
    formatCompactTokens,
    formatStatusBar,
    computeCodeLensMetrics,
    buildSymbolContract,
    buildSidebarHtml
};

