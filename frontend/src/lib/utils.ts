import clsx, { type ClassValue } from 'clsx';

export function cn(...values: ClassValue[]): string {
  return clsx(values);
}

export function initials(name: string): string {
  const parts = name.trim().split(/\s+/).filter(Boolean);
  if (parts.length === 0) return '?';
  if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
  return `${parts[0][0]}${parts[parts.length - 1][0]}`.toUpperCase();
}

export function profileCompletion(profile: {
  display_name: string;
  bio: string | null;
  location: string | null;
  website: string | null;
  birthday: string | null;
  avatar: unknown;
  cover: unknown;
}): number {
  const checks = [
    Boolean(profile.display_name),
    Boolean(profile.bio),
    Boolean(profile.location),
    Boolean(profile.website),
    Boolean(profile.birthday),
    Boolean(profile.avatar),
    Boolean(profile.cover),
  ];
  return Math.round((checks.filter(Boolean).length / checks.length) * 100);
}

export function formatBytes(bytes: number): string {
  if (bytes <= 0) return '0 B';
  const units = ['B', 'KB', 'MB', 'GB'];
  const exponent = Math.min(Math.floor(Math.log(bytes) / Math.log(1024)), units.length - 1);
  return `${(bytes / 1024 ** exponent).toFixed(exponent === 0 ? 0 : 1)} ${units[exponent]}`;
}
