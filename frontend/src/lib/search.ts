import type { SearchResults, SearchSection } from './types';

/**
 * What a section tab may show as its count.
 *
 * The API only computes totals for the sections a request asked for, so a count of 0 on
 * an unselected tab is not "nothing found", it is "never asked". Showing that zero was a
 * real bug: on the Groups tab, Posts and Reels dropped to 0 while both had results.
 * Return null instead, and the tab renders no badge at all.
 */
export function sectionBadge(
  totals: SearchResults['totals'],
  tab: SearchSection,
  active: SearchSection,
): number | null {
  if (tab === 'all') return null;
  if (active === 'all' || active === tab) return totals[tab];
  return null;
}
