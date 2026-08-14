/**
 * Breathing Border Extension
 *
 * Adds breathing effect to the separator between messages and input area.
 * - Green breathing when agent is thinking/replying
 * - Red breathing when a tool call errors
 * - Gray static when idle
 *
 * Input area: normal box-drawing borders, static mode color.
 */

import type { ExtensionAPI } from "@earendil-works/pi-coding-agent";
import { CustomEditor } from "@earendil-works/pi-coding-agent";
import type { TUI, EditorTheme } from "@earendil-works/pi-tui";
import type { KeybindingsManager } from "@earendil-works/pi-coding-agent";
import { truncateToWidth, visibleWidth } from "@earendil-works/pi-tui";

// ─── Shared animation state ──────────────────────────────────────────────────

type BreathState = "off" | "thinking" | "error";

let globalBreathState: BreathState = "off";
let globalPhase = 0;
let globalAnimTimer: ReturnType<typeof setInterval> | null = null;

function getBreathingAnsiColor(state: BreathState, phase: number): string {
	if (state === "off") return "";

	const brightness = 0.35 + 0.65 * (Math.sin(phase) * 0.5 + 0.5);

	if (state === "thinking") {
		const g = Math.round(200 * brightness);
		return `\x1b[38;2;${Math.round(50 * brightness)};${g};${Math.round(50 * brightness)}m`;
	}
	const r = Math.round(220 * brightness);
	return `\x1b[38;2;${r};${Math.round(30 * brightness)};${Math.round(30 * brightness)}m`;
}

/** Get the mode color for the input area border (static, no breathing). */
function getModeColor(): string {
	const mode = (globalThis as any).__PI_MODE || "plan";
	return mode === "plan"
		? "\x1b[38;2;95;135;255m"
		: "\x1b[38;2;255;136;0m";
}

function startGlobalAnimation(tui: TUI): void {
	if (globalAnimTimer) return;
	globalAnimTimer = setInterval(() => {
		globalPhase += 0.08;
		tui.requestRender();
	}, 40);
}

function stopGlobalAnimation(): void {
	if (globalAnimTimer !== null) {
		clearInterval(globalAnimTimer);
		globalAnimTimer = null;
	}
	globalPhase = 0;
}

// ─── Separator Widget (breathing line between messages and input) ────────────

function buildSeparatorLines(width: number): string[] {
	const reset = "\x1b[0m";
	const sepChar = "\u2500"; // ─
	const leftEnd = "\u2514"; // └
	const rightEnd = "\u2518"; // ┘
	const innerWidth = Math.max(0, width - visibleWidth(leftEnd) - visibleWidth(rightEnd));

	// Separator: gray when idle, breathing when active
	let sepColor: string;
	if (globalBreathState === "off") {
		sepColor = "\x1b[38;2;80;80;80m"; // dim gray
	} else {
		sepColor = getBreathingAnsiColor(globalBreathState, globalPhase);
	}

	// Mode status text (always mode color)
	const mode = (globalThis as any).__PI_MODE || "plan";
	const modeColor = mode === "plan"
		? "\x1b[38;2;95;135;255m"
		: "\x1b[38;2;255;136;0m";
	const modeEmoji = mode === "plan" ? "🔵" : "🟠";
	const modeLabel = mode === "plan" ? "PLAN" : "BUILD";
	const modeDesc = mode === "plan"
		? "Read-only analysis \u2022 No file modifications"
		: "Full access \u2022 All tools enabled";
	const modeText = `${modeColor}${modeEmoji} ${modeLabel} \u2014 ${modeDesc}${reset}`;

	return [
		`${sepColor}${leftEnd}${sepChar.repeat(innerWidth)}${rightEnd}${reset}`,
		truncateToWidth(modeText, width, ""),
	];
}

// ─── Input Editor (normal box-drawing borders, static mode color) ────────────

class ModeColorEditor extends CustomEditor {
	constructor(tui: TUI, theme: EditorTheme, kb: KeybindingsManager) {
		super(tui, theme, kb);
	}

	override render(width: number): string[] {
		const lines = super.render(width);
		if (lines.length === 0) return lines;

		const color = getModeColor();
		const reset = "\x1b[0m";
		const border = (text: string) => `${color}${text}${reset}`;

		return lines.map((line, i) => {
			const isTopBorder = i === 0;
			const isBottomBorder = i === lines.length - 1;

			if (isTopBorder) {
				// ┌──────────────────┐
				const inner = "\u2500".repeat(Math.max(0, width - 2));
				return border(`\u250c${inner}\u2510`);
			}

			if (isBottomBorder) {
				// └──────────────────┘ (preserve mode indicator like " NORMAL ")
				const stripped = line.replace(/\x1b\[[0-9;]*m/g, "").trim();
				const modeMatch = stripped.match(/\s+\S+\s*$/);
				const modeSuffix = modeMatch ? modeMatch[0] : "";
				const inner = "\u2500".repeat(Math.max(0, width - 2 - visibleWidth(modeSuffix)));
				return `${color}\u2514${inner}\u2518${modeSuffix}${reset}`;
			}

			// │ input text                                         │
			const stripped = line.replace(/\x1b\[[0-9;]*m/g, "");
			const contentWidth = Math.max(0, width - 4); // │ + space + space + │
			const truncated = truncateToWidth(stripped, contentWidth, "");
			const padding = Math.max(0, contentWidth - visibleWidth(truncated));

			return `${color}\u2502${reset} ${truncated}${" ".repeat(padding)} ${color}\u2502${reset}`;
		});
	}
}

// ─── Extension Entry ────────────────────────────────────────────────────────

export default function breathingBorderExtension(pi: ExtensionAPI): void {
	let currentTui: TUI | null = null;

	pi.on("session_start", (_event, ctx) => {
		ctx.ui.setEditorComponent((tui, _theme, kb) => {
			currentTui = tui;
			return new ModeColorEditor(tui, _theme, kb);
		});

		ctx.ui.setWidget("breathing-separator", () => ({
			render: (width: number) => buildSeparatorLines(width),
			invalidate: () => {},
		}));
	});

	pi.on("agent_start", () => {
		globalBreathState = "thinking";
		if (currentTui) startGlobalAnimation(currentTui);
	});

	pi.on("tool_result", (event) => {
		if (event.isError) {
			globalBreathState = "error";
		}
	});

	pi.on("agent_settled", () => {
		globalBreathState = "off";
		stopGlobalAnimation();
		if (currentTui) currentTui.requestRender();
	});

	pi.on("session_shutdown", () => {
		globalBreathState = "off";
		stopGlobalAnimation();
		currentTui = null;
	});
}
