import { describe, expect, it } from 'vitest';
import { sectionBadge } from '@/lib/search';

const totals = { people: 0, posts: 2, groups: 2, pages: 1, reels: 1 };

describe('search tab badges', () => {
  it('shows every section count when the search covered every section', () => {
    expect(sectionBadge(totals, 'posts', 'all')).toBe(2);
    expect(sectionBadge(totals, 'reels', 'all')).toBe(1);
  });

  it('keeps the selected section count when only that section was fetched', () => {
    expect(sectionBadge(totals, 'groups', 'groups')).toBe(2);
  });

  it('hides the badge instead of showing a false zero for a section never fetched', () => {
    // the regression: on the Groups tab, Posts and Reels used to read 0
    expect(sectionBadge(totals, 'posts', 'groups')).toBeNull();
    expect(sectionBadge(totals, 'reels', 'groups')).toBeNull();
    expect(sectionBadge(totals, 'people', 'groups')).toBeNull();
  });

  it('never labels the All tab with a number', () => {
    expect(sectionBadge(totals, 'all', 'all')).toBeNull();
    expect(sectionBadge(totals, 'all', 'groups')).toBeNull();
  });
});
