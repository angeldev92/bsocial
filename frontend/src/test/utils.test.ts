import { describe, expect, it } from 'vitest';
import { formatBytes, initials, profileCompletion } from '@/lib/utils';

describe('utils', () => {
  it('builds initials from a display name', () => {
    expect(initials('Nadia Hassan')).toBe('NH');
    expect(initials('Bsocial')).toBe('BS');
    expect(initials('   ')).toBe('?');
  });

  it('computes profile completion from real fields', () => {
    const empty = {
      display_name: 'Nadia',
      bio: null,
      location: null,
      website: null,
      birthday: null,
      avatar: null,
      cover: null,
    };
    expect(profileCompletion(empty)).toBe(14);
    expect(profileCompletion({ ...empty, bio: 'hi', avatar: { id: '1' } })).toBe(43);
  });

  it('formats byte sizes', () => {
    expect(formatBytes(0)).toBe('0 B');
    expect(formatBytes(2048)).toBe('2.0 KB');
    expect(formatBytes(5 * 1024 * 1024)).toBe('5.0 MB');
  });
});
