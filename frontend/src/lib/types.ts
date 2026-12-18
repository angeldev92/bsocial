export type Role = 'user' | 'moderator' | 'admin';
export type UserStatus = 'active' | 'suspended' | 'banned' | 'deactivated' | 'deleted';
export type ProfileVisibility = 'public' | 'private';
export type Audience = 'public' | 'followers' | 'private';
export type ThemeName = 'bsocial-dark' | 'bsocial-light' | 'midnight' | 'ember';
export type Language = 'en' | 'ar';

export interface Media {
  id: string;
  kind: string;
  width: number | null;
  height: number | null;
  url: string;
  thumbnail_url: string | null;
}

export interface Profile {
  display_name: string;
  bio: string | null;
  location: string | null;
  website: string | null;
  gender: string | null;
  birthday: string | null;
  birthday_visibility: Audience;
  visibility: ProfileVisibility;
  verification_status: string;
  avatar: Media | null;
  cover: Media | null;
}

export interface Settings {
  language: Language;
  theme: ThemeName;
  reduced_motion: boolean;
  email_notifications: boolean;
  who_can_follow: 'everyone' | 'followers';
  who_can_message: 'everyone' | 'followers';
  show_activity_status: boolean;
}

export interface Me {
  id: string;
  email: string;
  username: string;
  role: Role;
  status: UserStatus;
  email_verified: boolean;
  two_factor_enabled: boolean;
  display_name: string;
  avatar_url: string | null;
  created_at: string;
  settings: Settings;
  profile: Profile;
}

export interface UserCard {
  id: string;
  username: string;
  display_name: string;
  avatar_url: string | null;
  is_following: boolean;
  follows_you: boolean;
  is_private: boolean;
}

export interface PublicUser extends UserCard {
  bio: string | null;
  location: string | null;
  website: string | null;
  birthday: string | null;
  profile: Profile | null;
  followers_count: number;
  following_count: number;
  posts_count: number;
  restricted: boolean;
  follow_status: string | null;
  is_blocked: boolean;
  joined_at: string;
}

export interface Page<T> {
  items: T[];
  total: number;
  limit: number;
  offset: number;
  has_more: boolean;
}

export interface Session {
  id: string;
  device_name: string;
  ip_address: string | null;
  user_agent: string | null;
  created_at: string;
  last_used_at: string | null;
  expires_at: string;
  revoked_at: string | null;
  trusted: boolean;
  current: boolean;
}

export interface LoginEvent {
  id: string;
  success: boolean;
  method: string;
  failure_reason: string | null;
  ip_address: string | null;
  user_agent: string | null;
  created_at: string;
}

export interface FollowRequest {
  id: string;
  user: UserCard;
  created_at: string;
}

export interface AuthResponse {
  access_token: string;
  token_type: string;
  expires_in: number;
  user: Me;
}

export interface AdminUser {
  id: string;
  username: string;
  email: string;
  display_name: string;
  role: Role;
  status: UserStatus;
  email_verified: boolean;
  created_at: string;
  last_login_at: string | null;
  suspended_until: string | null;
  moderation_reason: string | null;
}

export interface AdminStats {
  total_users: number;
  active_users_30d: number;
  new_users_7d: number;
  verified_users: number;
  suspended_users: number;
  pending_reports: number;
  media_storage_bytes: number;
}

export interface AuditLog {
  id: string;
  actor_id: string | null;
  action: string;
  target_type: string | null;
  target_id: string | null;
  metadata: Record<string, unknown> | null;
  ip_address: string | null;
  created_at: string;
}
