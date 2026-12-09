<script lang="ts">
	// Track / Star toggle for the personal lists. Signed out, it links to sign-up.
	import { page } from '$app/state';
	import { session } from '#lib/auth.svelte.ts';

	interface Props {
		on: boolean;
		/** e.g. ['☆ Track', '★ Tracking'] */
		labels: [string, string];
		/** Tooltip / accessible name, e.g. "Track HB 15" */
		title: string;
		ontoggle: (on: boolean) => Promise<void>;
		/** Icon only (table rows) */
		compact?: boolean;
	}
	let { on, labels, title, ontoggle, compact = false }: Props = $props();
	let busy = $state(false);
	let failed = $state(false);

	async function click(e: MouseEvent) {
		e.stopPropagation();
		busy = true;
		failed = false;
		try {
			await ontoggle(!on);
		} catch {
			failed = true;
		} finally {
			busy = false;
		}
	}
	const text = $derived(compact ? (on ? '★' : '☆') : labels[on ? 1 : 0]);
</script>

{#if session.user}
	<button class="star" class:on class:compact aria-pressed={on} {title} aria-label={title} disabled={busy} onclick={click}>
		{text}{#if failed}<span class="err"> (failed)</span>{/if}
	</button>
{:else if session.loaded}
	<a class="star" class:compact href="/signup?next={encodeURIComponent(page.url.pathname + page.url.search)}"
		title="Create a free account to {title.toLowerCase()}" aria-label="{title} (needs a free account)">{text}</a>
{/if}

<style>
	.star {
		display: inline-flex;
		align-items: center;
		gap: 4px;
		height: 32px;
		padding: 0 12px;
		border: 1px solid var(--border);
		border-radius: 8px;
		background: var(--surface);
		color: var(--text);
		font: inherit;
		font-size: 14px;
		white-space: nowrap;
		cursor: pointer;
		text-decoration: none;
	}
	.star:hover {
		border-color: #c99c14;
	}
	.star.on {
		border-color: #c99c14;
		background: color-mix(in srgb, #f4dc7a 30%, var(--surface));
	}
	.star.compact {
		height: auto;
		padding: 0 4px;
		border: 0;
		background: none;
		font-size: 18px;
		line-height: 1;
		color: var(--muted);
	}
	.star.compact.on {
		color: #c99c14;
		background: none;
	}
	.star:disabled {
		opacity: 0.6;
	}
	.err {
		color: var(--danger);
		font-size: 12px;
	}
</style>
