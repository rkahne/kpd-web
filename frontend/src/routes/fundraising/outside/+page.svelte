<script lang="ts">
	import { goto } from '$app/navigation';
	import { outsideHref } from '#lib/fundraising.ts';
	import { fmtMoney } from '#lib/format.ts';

	let { data } = $props();

	let query = $state('');
	let type = $state<'all' | 'ie' | 'other'>('all');
	const YEARS = [2026, 2025, 2024, 2023];

	type Group = (typeof data.groups)[number];
	/** A group's finance-report spending and its IE reports mostly cover the same
	 *  money (filed twice, on different schedules), so the estimate is the larger
	 *  of the two, never the sum. National groups file only IE reports. */
	const total = (g: Group) => Math.max(g.spent, g.ie_support + g.ie_oppose);

	type SortKey = 'committee' | 'raised' | 'total' | 'spent' | 'ie_support' | 'ie_oppose';
	const val = (g: Group, k: Exclude<SortKey, 'committee'>) => (k === 'total' ? total(g) : g[k]);
	let sortKey = $state<SortKey>('total');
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
		return out.sort((a, b) => {
			const c = k === 'committee' ? a.committee.localeCompare(b.committee) : val(a, k) - val(b, k);
			return sortDesc ? -c : c;
		});
	});
	const totals = $derived({
		raised: data.groups.reduce((n, g) => n + g.raised, 0),
		total: data.groups.reduce((n, g) => n + total(g), 0),
		ie: data.groups.reduce((n, g) => n + g.ie_support + g.ie_oppose, 0)
	});
	const top = $derived(Math.max(1, ...data.groups.map((g) => Math.max(g.raised, total(g)))));
	const period = $derived(data.year ? `in ${data.year}` : 'since Nov 2022');
</script>

<svelte:head><title>Outside groups · Fundraising · Kentucky Political Data</title></svelte:head>

<h1 class="page-title">Outside groups</h1>
<p class="muted sub">
	Independent-expenditure groups and other committees that spend independently of candidates. {data.groups.length} groups raised
	{fmtMoney(totals.raised)} and spent about {fmtMoney(totals.total)} {period}, including {fmtMoney(totals.ie)} in independent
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
				<th rowspan="2" aria-sort={ariaSort('committee')}><button onclick={() => sortBy('committee')}>Group{arrow('committee')}</button></th>
				<th rowspan="2" class="c-bar" aria-sort={ariaSort('raised')}><button onclick={() => sortBy('raised')}>Raised{arrow('raised')}</button></th>
				<th rowspan="2" class="c-bar" aria-sort={ariaSort('total')}>
					<button onclick={() => sortBy('total')} title="The larger of the group's finance-report spending and its independent-expenditure reports">Total spending{arrow('total')}</button>
				</th>
				<th colspan="3" class="span">Reported as <span class="hint">(overlapping, so not added up)</span></th>
			</tr>
			<tr>
				<th class="num" aria-sort={ariaSort('spent')}>
					<button onclick={() => sortBy('spent')} title="All payments on the group's own KREF finance reports">Finance reports{arrow('spent')}</button>
				</th>
				<th class="num" aria-sort={ariaSort('ie_support')}>
					<button onclick={() => sortBy('ie_support')} title="Independent-expenditure reports supporting a named candidate">IE for{arrow('ie_support')}</button>
				</th>
				<th class="num" aria-sort={ariaSort('ie_oppose')}>
					<button onclick={() => sortBy('ie_oppose')} title="Independent-expenditure reports opposing a named candidate">IE against{arrow('ie_oppose')}</button>
				</th>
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
						<div class="bar-cell"><span class="bar"><span style:width="{(100 * total(g)) / top}%"></span></span><span class="num">{fmtMoney(total(g))}</span></div>
					</td>
					<td class="num">
						{#if g.spent > 0 || g.expenditures > 0}{fmtMoney(g.spent)}
						{:else}<span class="muted small" title="No finance reports filed with KREF (e.g. national groups); see its independent-expenditure reports">Not reported</span>{/if}
					</td>
					<td class="num">{g.ie_support ? fmtMoney(g.ie_support) : '—'}</td>
					<td class="num">{g.ie_oppose ? fmtMoney(g.ie_oppose) : '—'}</td>
				</tr>
			{:else}
				<tr><td colspan="6" class="muted">No groups match.</td></tr>
			{/each}
		</tbody>
	</table>
</section>

<p class="muted note">
	Source: KREF reports by Independent Expenditure-Only Committees and other groups that filed independent-expenditure reports.
	A group's spending shows up twice at KREF: as payments on its own finance reports, and as independent-expenditure (IE)
	reports naming the candidate it supported or opposed. These mostly cover the same money but are filed on different schedules,
	so "Total spending" is the larger of the two rather than their sum. IE reports are available from December 2025 on; national
	groups that don't file finance reports with KREF show IE reports only.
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
	th.span {
		text-align: center;
		border-bottom: 1px solid var(--border);
	}
	.hint {
		font-weight: 400;
		text-transform: none;
		letter-spacing: 0;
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
