// The signed-in user's personal lists (Free tier): tracked bills and starred
// races. Loaded once per sign-in and updated optimistically; the API is the
// source of truth.

import type { RaceOption } from '#lib/api.ts';
import { authedCall, session } from '#lib/auth.svelte.ts';

export interface TrackedBill {
	year: number;
	bill_num: string;
	title: string | null;
	last_action: string | null;
	passed_house: boolean;
	passed_senate: boolean;
	passed: boolean;
	veto: boolean;
}

export interface StarredRace {
	id: number;
	race: string;
	party: string | null;
	counties: string[] | null;
	label: string;
	year: number;
	election: 'general' | 'primary';
}

export const lists = $state<{ userId: number | null; loaded: boolean; bills: TrackedBill[]; races: StarredRace[] }>({
	userId: null,
	/** false while the signed-in user's lists are being fetched */
	loaded: false,
	bills: [],
	races: []
});

/** Fetch the lists if the signed-in user changed (no-op when they're current). */
export async function loadLists(): Promise<void> {
	const id = session.user?.id ?? null;
	if (id === lists.userId) return;
	lists.userId = id;
	lists.bills = [];
	lists.races = [];
	lists.loaded = id == null;
	if (id == null) return;
	const [bills, races] = await Promise.all([
		authedCall<TrackedBill[]>('/me/bills'),
		authedCall<StarredRace[]>('/me/races')
	]).catch(() => [[], []] as [TrackedBill[], StarredRace[]]);
	if (lists.userId === id) {
		lists.bills = bills;
		lists.races = races;
		lists.loaded = true;
	}
}

// ---- bills -----------------------------------------------------------------------

export const isTracked = (year: number, billNum: string) =>
	lists.bills.some((b) => b.year === year && b.bill_num === billNum.toLowerCase());

export async function setTracked(year: number, billNum: string, on: boolean, info?: Partial<TrackedBill>) {
	const b = billNum.toLowerCase();
	const before = lists.bills;
	lists.bills = on
		? [...before, { year, bill_num: b, title: null, last_action: null, passed_house: false, passed_senate: false, passed: false, veto: false, ...info, }]
		: before.filter((x) => !(x.year === year && x.bill_num === b));
	try {
		await authedCall(`/me/bills/${year}/${encodeURIComponent(b)}`, { method: on ? 'PUT' : 'DELETE' });
	} catch (e) {
		lists.bills = before;
		throw e;
	}
}

// ---- races -----------------------------------------------------------------------

/** Identity of a race across years: race + primary party + county split. */
export const raceKey = (o: { race: string; party: string | null; counties?: string[] | null }) =>
	`${o.race}|${o.party ?? ''}|${[...(o.counties ?? [])].map((c) => c.toLowerCase()).sort().join(',')}`;

export const starredFor = (o: RaceOption) => lists.races.find((r) => raceKey(r) === raceKey(o));

export async function setStarred(o: RaceOption, year: number, election: 'general' | 'primary', on: boolean) {
	const before = lists.races;
	const existing = starredFor(o);
	try {
		if (on) {
			const row = await authedCall<StarredRace>('/me/races', {
				method: 'POST',
				body: JSON.stringify({ race: o.race, party: o.party, counties: o.counties ?? null, label: o.label, year, election })
			});
			lists.races = [...before.filter((r) => r.id !== row.id), row];
		} else if (existing) {
			lists.races = before.filter((r) => r.id !== existing.id);
			await authedCall(`/me/races/${existing.id}`, { method: 'DELETE' });
		}
	} catch (e) {
		lists.races = before;
		throw e;
	}
}

/** Picker groups with the user's starred races moved into a "★ Starred" group on top. */
export function withStarred<G extends { group: string; options: RaceOption[] }>(groups: G[]): G[] {
	if (!lists.races.length) return groups;
	const keys = new Set(lists.races.map(raceKey));
	const starred = groups.flatMap((g) => g.options.filter((o) => keys.has(raceKey(o))));
	if (!starred.length) return groups;
	const rest = groups
		.map((g) => ({ ...g, options: g.options.filter((o) => !keys.has(raceKey(o))) }))
		.filter((g) => g.options.length);
	return [{ ...groups[0], group: '★ Starred', options: starred }, ...rest];
}
