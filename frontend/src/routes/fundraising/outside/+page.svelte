<script lang="ts">
	import { goto } from '$app/navigation';
	import { outsideHref } from '#lib/fundraising.ts';
	import { fmtMoney } from '#lib/format.ts';

	let { data } = $props();

	let query = $state('');
	let type = $state<'all' | 'ie' | 'other'>('all');
	const YEARS = [2026, 2025, 2024, 2023];

	// Column sort; null keeps the API's order (largest of raised / spent / IE first)
	type SortKey = 'committee' | 'raised' | 'spent' | 'ie_support' | 'ie_oppose';
	let sortKey = $state<SortKey | null>(null);
	let sortDesc = $state(true);
	function sortBy(key: SortKey) {
		if (sortKey === key) sortDesc = !sortDesc;
		else {
			sortKey = key;
			sortDesc = key !== 'committee';
		}
	}
	const ariaSort = (key: SortKey) => (sortKey === key ? (sortDesc ? 'descending' : 'ascending') : undefined);
	const arrow = (key: SortKey) => (sortKey === key ? (sortDesc ? ' ↓' : ' ↑') : '');

	const shown = $derived.by(() => {
		const out = data.groups.filter(
			(g) =>
				g.committee.toLowerCase().includes(query.toLowerCase().trim()) &&
				(type === 'all' || (type === 'ie') === g.committee_type.startsWith('Independent'))
		);
		const k = sortKey;
		if (!k) return out;
		return out.sort((a, b) => {
			const c = k === 'committee' ? a.committee.localeCompare(b.committee) : a[k] - b[k];
			return sortDesc ? -c : c;
		});
	});
	const totals = $derived({
		raised: data.groups.reduce((n, g) => n + g.raised, 0),
		spent: data.groups.reduce((n, g) => n + g.spent, 0),
		ie: data.groups.reduce((n, g) => n + g.ie_support + g.ie_oppose, 0)
	});
	const top = $derived(Math.max(1, ...data.groups.map((g) => Math.max(g.raised, g.spent))));
	const period = $derived(data.year ? `in ${data.year}` : 'since Nov 2022');
</script>

<svelte:head><title>Outside groups · Fundraising · Kentucky Political Data</title></svelte:head>

<h1 class="page-title">Outside groups</h1>
<p class="muted sub">
	Independent-expenditure groups and other committees that spend independently of candidates. {data.groups.length} groups raised
	{fmtMoney(totals.raised)} and spent {fmtMoney(totals.spent)} {period}, including {fmtMoney(totals.ie)} reported as independent
	expenditures for or against candidates.
</p>

<div class="filters">
	<input class="control" type="search" placeholder="Search groups…" bind:value={query} aria-label="Search groups" />
	<div class="segmented" role="group" aria-label="Period">
		<button aria-pressed={!data.year} onclick={() => goto('/fundraising/outside', { reset: false })}>All</button>
		{#each YEARS as y (y)}
			<button aria-pressed={data.year === y} onclick={() => goto(`?year=${y}`, { reset: false })}>{y}</button>
		{/each}
	</div>
	<select class="control" bind:value={type} aria-label="Committee type">
		<option value="all">All committee types</option>
		<option value="ie">Independent expenditure-only</option>
		<option value="other">Other committees</option>
	</select>
</div>

<section class="card">
	<table class="list-table">
		<thead>
			<tr>
				<th aria-sort={ariaSort('committee')}><button onclick={() => sortBy('committee')}>Group{arrow('committee')}</button></th>
				<th class="c-bar" aria-sort={ariaSort('raised')}><button onclick={() => sortBy('raised')}>Raised{arrow('raised')}</button></th>
				<th class="c-bar" aria-sort={ariaSort('spent')}><button onclick={() => sortBy('spent')}>Spent{arrow('spent')}</button></th>
				<th class="num" aria-sort={ariaSort('ie_support')}><button onclick={() => sortBy('ie_support')}>For candidates{arrow('ie_support')}</button></th>
				<th class="num" aria-sort={ariaSort('ie_oppose')}><button onclick={() => sortBy('ie_oppose')}>Against candidates{arrow('ie_oppose')}</button></th>
			</tr>
		</thead>
		<tbody>
			{#each shown as g (g.committee_key)}
				<tr>
					<td>
						<a class="who" href={outsideHref(g.committee_key)}>{g.committee}</a>
						<div class="muted small">{g.committee_type}</div>
					</td>
					<td class="c-bar">
						{#if g.raised > 0 || g.contributions > 0}
							<div class="bar-cell"><span class="bar"><span style:width="{(100 * g.raised) / top}%"></span></span><span class="num">{fmtMoney(g.raised)}</span></div>
						{:else}<span class="muted small" title="This group doesn't report contributions to KREF (e.g. national committees)">Not reported</span>{/if}
					</td>
					<td class="c-bar">
						{#if g.spent > 0 || g.expenditures > 0}
							<div class="bar-cell"><span class="bar"><span style:width="{(100 * g.spent) / top}%"></span></span><span class="num">{fmtMoney(g.spent)}</span></div>
						{:else}<span class="muted small" title="No expenditure reports filed with KREF; see its independent-expenditure reports">Not reported</span>{/if}
					</td>
					<td class="num">{g.ie_support ? fmtMoney(g.ie_support) : '—'}</td>
					<td class="num">{g.ie_oppose ? fmtMoney(g.ie_oppose) : '—'}</td>
				</tr>
			{:else}
				<tr><td colspan="5" class="muted">No groups match.</td></tr>
			{/each}
		</tbody>
	</table>
</section>

<p class="muted note">
	Source: KREF reports by Independent Expenditure-Only Committees and other groups that filed independent-expenditure reports.
	"For / against candidates" counts KREF independent-expenditure reports, available from December 2025 on. National groups that
	don't file contribution reports with KREF show spending only.
</p>

<style>
	.sub {
		margin: 0 0 14px;
		max-width: 90ch;
	}
	.filters {
		display: flex;
		gap: 10px;
		flex-wrap: wrap;
		margin-bottom: 12px;
	}
	.filters input {
		max-width: 280px;
	}
	.filters select {
		max-width: 240px;
	}
	.card {
		padding: 4px 0;
		overflow-x: auto;
	}
	.who {
		font-weight: 600;
		text-decoration: none;
	}
	.small {
		font-size: 12.5px;
	}
	.num {
		text-align: right;
		font-variant-numeric: tabular-nums;
		white-space: nowrap;
	}
	.list-table th.num {
		text-align: right;
	}
	th button {
		all: unset;
		cursor: pointer;
	}
	th button:hover,
	th button:focus-visible {
		text-decoration: underline;
	}
	.c-bar {
		width: 24%;
		min-width: 180px;
	}
	.bar-cell {
		display: flex;
		align-items: center;
		gap: 10px;
	}
	.bar {
		flex: 1;
		height: 8px;
		background: var(--surface-2);
		border-radius: 4px;
		overflow: hidden;
	}
	.bar span {
		display: block;
		height: 100%;
		border-radius: 0 4px 4px 0;
		background: #2a78d6;
	}
	@media (prefers-color-scheme: dark) {
		.bar span {
			background: #3987e5;
		}
	}
	.bar-cell .num {
		min-width: 88px;
	}
	.note {
		font-size: 12.5px;
		margin-top: 12px;
		max-width: 100ch;
	}
</style>
