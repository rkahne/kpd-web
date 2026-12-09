<script lang="ts">
	import { goto } from '$app/navigation';
	import { page } from '$app/state';
	import { authedCall, changePassword, session } from '#lib/auth.svelte.ts';
	import { lists, setStarred, setTracked, type StarredRace, type TrackedBill } from '#lib/lists.svelte.ts';
	import { billSlug, fmtBill } from '#lib/format.ts';
	import BillStatus from '#lib/components/leg/BillStatus.svelte';

	let current = $state('');
	let next = $state('');
	let confirm = $state('');
	let error = $state<string | null>(null);
	let done = $state(false);
	let busy = $state(false);

	$effect(() => {
		if (session.loaded && !session.user) goto('/login?next=/account');
	});

	const welcome = page.url.searchParams.has('welcome');
	const TIER = {
		free: ['Free account', 'Track bills and star elections. Subscriber features (district reports) are by arrangement.'],
		subscriber: ['Subscriber', 'Your account includes subscriber features, plus tracked bills and starred elections.'],
		admin: ['Administrator', 'Full access, including the Admin page.']
	} as const;

	// Refresh tracked bills on open, so titles and last actions are current
	let bills = $state<TrackedBill[] | null>(null);
	$effect(() => {
		if (!session.user) return;
		authedCall<TrackedBill[]>('/me/bills').then((b) => {
			bills = b;
			lists.bills = b;
		}).catch(() => (bills = lists.bills));
	});
	const shownBills = $derived((bills ?? lists.bills).filter((b) => lists.bills.some((x) => x.year === b.year && x.bill_num === b.bill_num)));
	const races = $derived([...lists.races].sort((a, b) => a.label.localeCompare(b.label)));
	let listError = $state<string | null>(null);

	async function untrack(b: TrackedBill) {
		listError = null;
		try {
			await setTracked(b.year, b.bill_num, false);
		} catch (e) {
			listError = (e as Error).message;
		}
	}
	async function unstar(r: StarredRace) {
		listError = null;
		try {
			await setStarred(r, r.year, r.election, false);
		} catch (e) {
			listError = (e as Error).message;
		}
	}
	function raceHref(r: StarredRace) {
		const q = new URLSearchParams({ year: String(r.year), type: r.election, race: r.race });
		if (r.party) q.set('party', r.party);
		if (r.counties?.length) q.set('counties', r.counties.join(','));
		return `/elections?${q}`;
	}

	async function submit(e: SubmitEvent) {
		e.preventDefault();
		error = null;
		done = false;
		if (next !== confirm) {
			error = "The new passwords don't match.";
			return;
		}
		busy = true;
		try {
			await changePassword(current, next);
			done = true;
			current = next = confirm = '';
		} catch (err) {
			error = (err as Error).message;
		} finally {
			busy = false;
		}
	}
</script>

<svelte:head><title>Account · Kentucky Political Data</title></svelte:head>

{#if session.user}
	<div class="page">
		<h1 class="page-title">My account</h1>
		<p class="muted intro">
			Signed in as <strong>{session.user.username}</strong> · <span class="tier">{TIER[session.user.tier][0]}</span>
			· {TIER[session.user.tier][1]}
		</p>
		{#if welcome}
			<p class="welcome card" role="status">
				Welcome! Use <strong>☆ Track</strong> on any bill in <a href="/legislation">Legislation</a>, and
				<strong>☆ Star</strong> next to the race picker in <a href="/elections">Elections</a>. They'll be listed here.
			</p>
		{/if}
		{#if listError}<p class="error" role="alert">{listError}</p>{/if}

		<section class="card list">
			<h2>Tracked bills <span class="muted n">{shownBills.length || ''}</span></h2>
			{#if shownBills.length}
				<table class="list-table">
					<thead><tr><th>Bill</th><th>Title &amp; last action</th><th>Status</th><th></th></tr></thead>
					<tbody>
						{#each shownBills as b (`${b.year}-${b.bill_num}`)}
							<tr>
								<td class="nowrap">
									<a class="bill" href="/legislation/{b.year}/bills/{billSlug(b.bill_num)}">{fmtBill(b.bill_num)}</a>
									<div class="muted small">{b.year}</div>
								</td>
								<td>
									<div>{b.title ?? ''}</div>
									{#if b.last_action}<div class="muted small">{b.last_action}</div>{/if}
								</td>
								<td class="status"><BillStatus {...b} origin={b.bill_num.startsWith('h') ? 'House' : 'Senate'} /></td>
								<td><button class="link" onclick={() => untrack(b)}>Untrack</button></td>
							</tr>
						{/each}
					</tbody>
				</table>
			{:else}
				<p class="muted">No tracked bills yet. Open a bill in <a href="/legislation">Legislation</a> and choose <strong>☆ Track</strong>.</p>
			{/if}
		</section>

		<section class="card list">
			<h2>Starred elections <span class="muted n">{races.length || ''}</span></h2>
			{#if races.length}
				<p class="muted small">Starred races are listed first in the Elections race picker, in every year they're on the ballot.</p>
				<ul class="races">
					{#each races as r (r.id)}
						<li>
							<a href={raceHref(r)}>{r.label}</a>
							<span class="muted small">{r.year} {r.election}</span>
							<button class="link" onclick={() => unstar(r)}>Remove</button>
						</li>
					{/each}
				</ul>
			{:else}
				<p class="muted">No starred elections yet. Pick a race in <a href="/elections">Elections</a> and choose <strong>☆ Star</strong>.</p>
			{/if}
		</section>
	</div>

	<div class="wrap">
		<form class="card" onsubmit={submit}>
			<h2>Change password</h2>
			<p class="muted">Changing your password signs out your other sessions.</p>
			<label class="label" for="c">Current password</label>
			<input id="c" class="control" type="password" autocomplete="current-password" bind:value={current} required />
			<label class="label" for="n">New password <span class="muted">(10+ characters)</span></label>
			<input id="n" class="control" type="password" autocomplete="new-password" minlength="10" bind:value={next} required />
			<label class="label" for="r">Repeat new password</label>
			<input id="r" class="control" type="password" autocomplete="new-password" bind:value={confirm} required />
			{#if error}<p class="error" role="alert">{error}</p>{/if}
			{#if done}<p class="ok" role="status">Password changed.</p>{/if}
			<button class="primary" type="submit" disabled={busy}>Change password</button>
		</form>
	</div>
{/if}

<style>
	.page {
		max-width: 960px;
		margin: 0 auto;
	}
	.intro {
		margin: 0 0 14px;
	}
	.tier {
		font-weight: 600;
		color: var(--text);
	}
	.welcome {
		padding: 12px 16px;
		margin: 0 0 14px;
		border-left: 4px solid var(--accent);
	}
	.list {
		padding: 16px;
		margin-bottom: 16px;
	}
	h2 {
		font-size: 17px;
		margin: 0 0 10px;
	}
	.n {
		font-weight: 400;
		font-size: 14px;
	}
	.bill {
		font-weight: 700;
		text-decoration: none;
	}
	.nowrap {
		white-space: nowrap;
	}
	.small {
		font-size: 12.5px;
	}
	.status {
		width: 170px;
	}
	.link {
		all: unset;
		color: var(--accent);
		cursor: pointer;
		font-size: 13px;
	}
	.link:hover {
		text-decoration: underline;
	}
	.races {
		list-style: none;
		margin: 0;
		padding: 0;
	}
	.races li {
		display: flex;
		gap: 10px;
		align-items: baseline;
		padding: 7px 0;
		border-bottom: 1px solid var(--border);
	}
	.races li a {
		flex: 1;
	}
	.wrap {
		max-width: 440px;
		margin: 24px auto;
	}
	form {
		padding: 24px;
		display: flex;
		flex-direction: column;
	}
	.label {
		margin-top: 12px;
	}
	.error {
		color: var(--danger);
		font-size: 14px;
	}
	.ok {
		color: var(--yea);
		font-size: 14px;
	}
	.primary {
		margin-top: 18px;
		height: 40px;
		border: 0;
		border-radius: 8px;
		background: var(--accent);
		color: #fff;
		font-weight: 600;
		cursor: pointer;
	}
</style>
