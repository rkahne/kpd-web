<script lang="ts">
	import { goto } from '$app/navigation';
	import { page } from '$app/state';
	import { signUp } from '#lib/auth.svelte.ts';

	let username = $state('');
	let password = $state('');
	let confirm = $state('');
	let website = $state(''); // honeypot: hidden from people
	let error = $state<string | null>(null);
	let busy = $state(false);

	// Only same-site paths ("/x", never "//evil.com" or "https://...")
	function nextPath(): string | null {
		const n = page.url.searchParams.get('next');
		return n && n.startsWith('/') && !n.startsWith('//') && !/^\/(login|signup)/.test(n) ? n : null;
	}

	async function submit(e: SubmitEvent) {
		e.preventDefault();
		error = null;
		if (password !== confirm) {
			error = "The passwords don't match.";
			return;
		}
		busy = true;
		try {
			await signUp(username.trim(), password, website);
			password = confirm = '';
			goto(nextPath() ?? '/account?welcome=1');
		} catch (err) {
			error = (err as Error).message;
		} finally {
			busy = false;
		}
	}
</script>

<svelte:head><title>Create account · Kentucky Political Data</title></svelte:head>

<div class="wrap">
	<form class="card" onsubmit={submit}>
		<img src="/kpd-logo.png" alt="" width="88" height="88" />
		<h1>Create a free account</h1>
		<ul class="perks">
			<li><strong>Track bills</strong> in the Legislation tab and see their latest action in one place</li>
			<li><strong>Star elections</strong> so they're at the top of the Elections race list, every year they're on the ballot</li>
		</ul>
		<label class="label" for="u">Username</label>
		<input id="u" class="control" autocomplete="username" bind:value={username} required minlength="3" maxlength="50"
			pattern={'[A-Za-z0-9._@+\-]{3,50}'} title="3-50 characters: letters, numbers, and . _ @ + -" />
		<label class="label" for="p">Password <span class="muted">(10+ characters)</span></label>
		<input id="p" class="control" type="password" autocomplete="new-password" minlength="10" bind:value={password} required />
		<label class="label" for="r">Repeat password</label>
		<input id="r" class="control" type="password" autocomplete="new-password" bind:value={confirm} required />
		<div class="hp" aria-hidden="true">
			<label for="w">Website</label>
			<input id="w" tabindex="-1" autocomplete="off" bind:value={website} />
		</div>
		{#if error}<p class="error" role="alert">{error}</p>{/if}
		<button class="primary" type="submit" disabled={busy || !username || !password || !confirm}>
			{busy ? 'Creating account…' : 'Create account'}
		</button>
		<p class="muted small">
			Already have an account? <a href="/login{page.url.search}">Sign in</a><br />
			There's no password reset by email: keep your password somewhere safe.<br />
			District reports and other subscriber features: email <a href="mailto:rkahne@gmail.com">rkahne@gmail.com</a>.
		</p>
	</form>
</div>

<style>
	.wrap {
		display: grid;
		place-items: center;
		padding: 40px 0;
	}
	form {
		width: min(400px, 100%);
		padding: 28px;
		display: flex;
		flex-direction: column;
	}
	img {
		align-self: center;
		border-radius: 50%;
		margin-bottom: 8px;
	}
	h1 {
		text-align: center;
		margin: 0;
		font-size: 22px;
	}
	.perks {
		margin: 12px 0 14px;
		padding-left: 18px;
		font-size: 14px;
		color: var(--muted);
	}
	.perks li + li {
		margin-top: 4px;
	}
	.label {
		margin-top: 10px;
	}
	/* Honeypot: off-screen rather than display:none, which some bots skip */
	.hp {
		position: absolute;
		left: -10000px;
		width: 1px;
		height: 1px;
		overflow: hidden;
	}
	.error {
		color: var(--danger);
		margin: 12px 0 0;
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
	.primary:disabled {
		opacity: 0.6;
		cursor: default;
	}
	.small {
		font-size: 13px;
		text-align: center;
		margin: 16px 0 0;
		line-height: 1.6;
	}
</style>
