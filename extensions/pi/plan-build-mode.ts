/**
 * Plan / Build Mode Extension
 *
 * Replicates OpenCode's Plan/Build mode switching in pi.
 *
 * Features:
 * - Two modes: Plan (blue, read-only) and Build (orange, full access)
 * - Switch via /plan, /build commands or Alt+1 (Plan), Alt+2 (Build) keyboard shortcuts
 * - Plan mode blocks write/edit/restricts bash to read-only commands
 * - Build mode restores full access
 * - Blue/orange visual indicators in footer and editor widget
 * - State persists across session restarts
 *
 * Usage:
 *   pi --extension ./plan-build-mode.ts
 *
 * Or install globally:
 *   cp plan-build-mode.ts ~/.pi/agent/extensions/
 *
 * To use Tab instead of Ctrl+Tab (like OpenCode), replace Key.ctrl("tab") with Key.tab.
 */

import type { ExtensionAPI, ExtensionContext } from "@earendil-works/pi-coding-agent";
import { Key } from "@earendil-works/pi-tui";
import { readFileSync, writeFileSync, existsSync, renameSync } from "node:fs";
import { join } from "node:path";

// ─── Types ───────────────────────────────────────────────────────────────────

type Mode = "plan" | "build";

interface PersistedState {
	mode: Mode;
}

// ─── Read-only bash command detection ────────────────────────────────────────

/**
 * Commands blocked in Plan mode (destructive patterns).
 */
const DESTRUCTIVE_PATTERNS = [
	/\brm\b/i,
	/\brmdir\b/i,
	/\bmv\b/i,
	/\bcp\b/i,
	/\bmkdir\b/i,
	/\btouch\b/i,
	/\bchmod\b/i,
	/\bchown\b/i,
	/\bchgrp\b/i,
	/\bln\b/i,
	/\btee\b/i,
	/\btruncate\b/i,
	/\bdd\b/i,
	/\bshred\b/i,
	/(^|[^<])>(?!>)/,
	/>>/,
	/\bnpm\s+(install|uninstall|update|ci|link|publish)/i,
	/\byarn\s+(add|remove|install|publish)/i,
	/\bpnpm\s+(add|remove|install|publish)/i,
	/\bpip\s+(install|uninstall)/i,
	/\bapt(-get)?\s+(install|remove|purge|update|upgrade)/i,
	/\bbrew\s+(install|uninstall|upgrade)/i,
	/\bgit\s+(add|commit|push|pull|merge|rebase|reset|checkout|branch\s+-[dD]|stash|cherry-pick|revert|tag|init|clone)/i,
	/\bsudo\b/i,
	/\bsu\b/i,
	/\bkill\b/i,
	/\bpkill\b/i,
	/\bkillall\b/i,
	/\breboot\b/i,
	/\bshutdown\b/i,
	/\bsystemctl\s+(start|stop|restart|enable|disable)/i,
	/\bservice\s+\S+\s+(start|stop|restart)/i,
	/\b(vim?|nano|emacs|code|subl)\b/i,
];

/**
 * Safe read-only commands allowed in Plan mode.
 */
const SAFE_READ_PATTERNS = [
	/^\s*cat\b/,
	/^\s*head\b/,
	/^\s*tail\b/,
	/^\s*less\b/,
	/^\s*more\b/,
	/^\s*grep\b/,
	/^\s*rg\b/,
	/^\s*find\b/,
	/^\s*fd\b/,
	/^\s*ls\b/,
	/^\s*eza\b/,
	/^\s*pwd\b/,
	/^\s*echo\b/,
	/^\s*printf\b/,
	/^\s*wc\b/,
	/^\s*sort\b/,
	/^\s*uniq\b/,
	/^\s*diff\b/,
	/^\s*file\b/,
	/^\s*stat\b/,
	/^\s*du\b/,
	/^\s*df\b/,
	/^\s*tree\b/,
	/^\s*which\b/,
	/^\s*whereis\b/,
	/^\s*type\b/,
	/^\s*env\b/,
	/^\s*printenv\b/,
	/^\s*uname\b/,
	/^\s*whoami\b/,
	/^\s*id\b/,
	/^\s*date\b/,
	/^\s*cal\b/,
	/^\s*uptime\b/,
	/^\s*ps\b/,
	/^\s*top\b/,
	/^\s*htop\b/,
	/^\s*free\b/,
	/^\s*git\s+(status|log|diff|show|branch|remote|config\s+--get)/i,
	/^\s*git\s+ls-/i,
	/^\s*npm\s+(list|ls|view|info|search|outdated|audit)/i,
	/^\s*yarn\s+(list|info|why|audit)/i,
	/^\s*node\s+--version/i,
	/^\s*python\s+--version/i,
	/^\s*curl\s/i,
	/^\s*wget\s+-O\s*-/i,
	/^\s*jq\b/,
	/^\s*sed\s+-n/i,
	/^\s*awk\b/,
	/^\s*bat\b/,
];

function isSafeReadCommand(command: string): boolean {
	const isDestructive = DESTRUCTIVE_PATTERNS.some((p) => p.test(command));
	const isSafe = SAFE_READ_PATTERNS.some((p) => p.test(command));
	return !isDestructive && isSafe;
}

// ─── Mode information strings ────────────────────────────────────────────────

const PLAN_MODE_INSTRUCTIONS = `You are in PLAN MODE.

You can ONLY read and analyze code. You CANNOT modify any files.

Available tools:
- read, ls, find, grep, rg (and other read-only tools)
- bash (restricted to read-only commands like cat, head, tail, grep, find, ls, etc.)
- Any other non-destructive tools configured

You may NOT use:
- write (creating/modifying files)
- edit (editing files)
- Any bash command that modifies files or system state

Your role:
- Explore and understand the codebase
- Analyze code for issues, patterns, and architecture
- Create a detailed plan of action under a "Plan:" header
- Ask clarifying questions when needed
- Do NOT attempt to implement changes

The user can switch to BUILD MODE (full access) via /build or Alt+2.`;

const BUILD_MODE_INSTRUCTIONS = `You are in BUILD MODE.

You have full access to all tools. You can read, write, and modify files.

You may implement changes, refactor code, and execute any commands needed.

Your role:
- Make the necessary changes to the codebase
- Test and verify your changes
- Commit or document changes as needed`;

// ─── Extension entry point ───────────────────────────────────────────────────

export default function planBuildModeExtension(pi: ExtensionAPI): void {
	// ── State ────────────────────────────────────────────────────────────────

	const MODIFYING_TOOLS: ReadonlySet<string> = new Set(["write", "edit"]);
	let currentMode: Mode = "plan";
	let savedToolsBeforePlan: string[] | undefined;
	const THEME_PATH = join(
		process.env.PI_CODING_AGENT_DIR || join(process.env.HOME || "", ".pi", "agent"),
		"themes",
		"mode-aware.json",
	);

	// ── Helpers ──────────────────────────────────────────────────────────────

	function getModeColor(_ctx: ExtensionContext): "accent" | "warning" {
		return currentMode === "plan" ? "accent" : "warning";
	}

	function getModeLabel(): string {
		return currentMode === "plan" ? "PLAN" : "BUILD";
	}

	function getModeEmoji(): string {
		return currentMode === "plan" ? "🔵" : "🟠";
	}

	/** Mode status now shown in separator gap line (breathing-border extension). */
	function updateModeUI(_ctx: ExtensionContext): void {
		// Status display is handled by breathing-border extension
	}

	/** Update theme file border color to match current mode. */
	function updateThemeBorder(): void {
		if (!existsSync(THEME_PATH)) return;
		try {
			const theme = JSON.parse(readFileSync(THEME_PATH, "utf-8"));
			const colorVar = currentMode === "plan" ? "planThinking" : "buildThinking";
			const thinkingTokens = ["thinkingOff", "thinkingMinimal", "thinkingLow",
				"thinkingMedium", "thinkingHigh", "thinkingXhigh", "bashMode"];
			for (const token of thinkingTokens) {
				theme.colors[token] = colorVar;
			}
			const newContent = JSON.stringify(theme, null, "\t") + "\n";
			// Write to temp file then rename for reliable watcher detection
			const tmpPath = THEME_PATH + ".tmp";
			writeFileSync(tmpPath, newContent, "utf-8");
			renameSync(tmpPath, THEME_PATH);
		} catch {
			// Ignore errors; theme hot-reload is best-effort
		}
	}

	/** Persist current mode to session so it survives restart. */
	function persistState(): void {
		pi.appendEntry<PersistedState>("plan-build-mode", { mode: currentMode });
	}

	// ── Mode switching logic ─────────────────────────────────────────────────

	function enterPlanMode(ctx: ExtensionContext): void {
		if (currentMode === "plan") return;
		currentMode = "plan";
		globalThis.__PI_MODE = "plan";

		// Save and restrict tools
		savedToolsBeforePlan = pi.getActiveTools();
		const planTools = savedToolsBeforePlan.filter(
			(name) => !MODIFYING_TOOLS.has(name),
		);
		pi.setActiveTools(planTools);

		updateModeUI(ctx);
		updateThemeBorder();
		persistState();
	}

	function enterBuildMode(ctx: ExtensionContext): void {
		if (currentMode === "build") return;
		currentMode = "build";
		globalThis.__PI_MODE = "build";

		// Restore full tools
		if (savedToolsBeforePlan) {
			pi.setActiveTools(savedToolsBeforePlan);
			savedToolsBeforePlan = undefined;
		}

		updateModeUI(ctx);
		updateThemeBorder();
		persistState();
	}

	function toggleMode(ctx: ExtensionContext): void {
		// No longer used; kept for backwards compatibility
		enterPlanMode(ctx);
	}

	// ── Commands ─────────────────────────────────────────────────────────────

	pi.registerCommand("plan", {
		handler: async (_args, ctx) => enterPlanMode(ctx),
	});

	pi.registerCommand("build", {
		description: "Switch to Build mode (full access)",
		handler: async (_args, ctx) => enterBuildMode(ctx),
	});

	// ── Keyboard shortcuts ───────────────────────────────────────────────────
	// Alt+1 → Plan mode, Alt+2 → Build mode
	// (Ctrl+number doesn't work in most terminals; Alt+number does.)

	pi.registerShortcut(Key.alt("1"), {
		description: "Switch to Plan mode (read-only)",
		handler: async (ctx) => enterPlanMode(ctx),
	});

	pi.registerShortcut(Key.alt("2"), {
		description: "Switch to Build mode (full access)",
		handler: async (ctx) => enterBuildMode(ctx),
	});

	// ── Tool blocking: Plan mode restrictions ────────────────────────────────

	pi.on("tool_call", async (event, ctx) => {
		if (currentMode !== "plan") return;

		// Block any tool that modifies files
		if (MODIFYING_TOOLS.has(event.toolName)) {
			return {
				block: true,
				reason:
					`${event.toolName} is disabled in Plan mode (read-only). ` +
					"Use /build or press Alt+2 to switch to Build mode.",
			};
		}

		// Restrict bash to read-only commands
		if (event.toolName === "bash") {
			const command = event.input.command as string;
			if (!isSafeReadCommand(command)) {
				return {
					block: true,
					reason:
						`This command is not allowed in Plan mode (read-only). ` +
						`Use /build or press Alt+2 to switch to Build mode.\n` +
						`Command: ${command}`,
				};
			}
		}
	});

	// ── Inject mode context into agent prompts ───────────────────────────────

	pi.on("before_agent_start", async (event, ctx) => {
		const modeMessage = currentMode === "plan"
			? {
					customType: "plan-mode-context",
					content: PLAN_MODE_INSTRUCTIONS,
					display: false,
				}
			: {
					customType: "build-mode-context",
					content: BUILD_MODE_INSTRUCTIONS,
					display: false,
				};

		return {
			message: modeMessage,
			systemPrompt:
				event.systemPrompt +
				(currentMode === "plan"
					? "\n\nYou are currently in PLAN MODE. You can only read and analyze code. Do NOT modify any files or run destructive commands."
					: ""),
		};
	});

	// ── Session state restore ────────────────────────────────────────────────

	pi.on("session_start", async (_event, ctx) => {
		// Restore mode from persisted session state
		const entries = ctx.sessionManager.getEntries();
		globalThis.__PI_MODE = "plan";  // default
		const modeEntry = entries
			.filter(
				(e: { type: string; customType?: string }) =>
					e.type === "custom" && e.customType === "plan-build-mode",
			)
			.pop() as { data?: PersistedState } | undefined;

		if (modeEntry?.data?.mode) {
			currentMode = modeEntry.data.mode;
		} else {
			// Default to plan mode on fresh session
			currentMode = "plan";
		}
		globalThis.__PI_MODE = currentMode;

		// Apply tool restrictions based on current mode
		if (currentMode === "plan") {
			savedToolsBeforePlan = pi.getActiveTools();
			const planTools = savedToolsBeforePlan.filter(
				(name) => !MODIFYING_TOOLS.has(name),
			);
			pi.setActiveTools(planTools);
		}

		updateModeUI(ctx);
		updateThemeBorder();
	});
}
