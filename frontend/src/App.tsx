import { Route, Routes } from 'react-router-dom';
import { AppShell } from '@/components/layout/AppShell';
import { ProtectedRoute } from '@/components/layout/ProtectedRoute';
import { LandingPage } from '@/features/landing/LandingPage';
import { LoginPage } from '@/features/auth/LoginPage';
import { RegisterPage } from '@/features/auth/RegisterPage';
import { VerifyEmailPage } from '@/features/auth/VerifyEmailPage';
import { ForgotPasswordPage } from '@/features/auth/ForgotPasswordPage';
import { ResetPasswordPage } from '@/features/auth/ResetPasswordPage';
import { HomePage } from '@/features/home/HomePage';
import { DiscoverPage } from '@/features/people/DiscoverPage';
import { FriendsPage } from '@/features/friends/FriendsPage';
import { NotificationsPage } from '@/features/notifications/NotificationsPage';
import { MessagesPage } from '@/features/messages/MessagesPage';
import { ReelsPage } from '@/features/reels/ReelsPage';
import { SearchPage } from '@/features/search/SearchPage';
import { GroupDetailPage, GroupsPage } from '@/features/groups/GroupsPage';
import { JoinGroupPage } from '@/features/groups/JoinGroupPage';
import { PageDetailPage, PagesPage } from '@/features/pages/PagesPage';
import { ModerationPage } from '@/features/moderation/ModerationPage';
import { ProfilePage } from '@/features/profile/ProfilePage';
import { SettingsLayout } from '@/features/settings/SettingsLayout';
import { ProfileSettingsPage } from '@/features/settings/ProfileSettingsPage';
import { AccountSettingsPage } from '@/features/settings/AccountSettingsPage';
import { AppearanceSettingsPage } from '@/features/settings/AppearanceSettingsPage';
import { AdminPage } from '@/features/admin/AdminPage';
import { NotFoundPage } from '@/features/NotFoundPage';

export function App() {
  return (
    <Routes>
      <Route path="/" element={<LandingPage />} />
      <Route path="/login" element={<LoginPage />} />
      <Route path="/register" element={<RegisterPage />} />
      <Route path="/verify-email" element={<VerifyEmailPage />} />
      <Route path="/forgot-password" element={<ForgotPasswordPage />} />
      <Route path="/reset-password" element={<ResetPasswordPage />} />

      <Route
        path="/home"
        element={
          <ProtectedRoute>
            <AppShell>
              <HomePage />
            </AppShell>
          </ProtectedRoute>
        }
      />
      <Route
        path="/discover"
        element={
          <ProtectedRoute>
            <AppShell>
              <DiscoverPage />
            </AppShell>
          </ProtectedRoute>
        }
      />
      <Route
        path="/messages"
        element={
          <ProtectedRoute>
            <AppShell>
              <MessagesPage />
            </AppShell>
          </ProtectedRoute>
        }
      />
      <Route
        path="/search"
        element={
          <ProtectedRoute>
            <AppShell>
              <SearchPage />
            </AppShell>
          </ProtectedRoute>
        }
      />
      <Route
        path="/groups"
        element={
          <ProtectedRoute>
            <AppShell>
              <GroupsPage />
            </AppShell>
          </ProtectedRoute>
        }
      />
      <Route
        path="/join/:token"
        element={
          <ProtectedRoute>
            <AppShell>
              <JoinGroupPage />
            </AppShell>
          </ProtectedRoute>
        }
      />
      <Route
        path="/groups/:slug"
        element={
          <ProtectedRoute>
            <AppShell>
              <GroupDetailPage />
            </AppShell>
          </ProtectedRoute>
        }
      />
      <Route
        path="/moderation"
        element={
          <ProtectedRoute>
            <AppShell>
              <ModerationPage />
            </AppShell>
          </ProtectedRoute>
        }
      />
      <Route
        path="/pages"
        element={
          <ProtectedRoute>
            <AppShell>
              <PagesPage />
            </AppShell>
          </ProtectedRoute>
        }
      />
      <Route
        path="/pages/:slug"
        element={
          <ProtectedRoute>
            <AppShell>
              <PageDetailPage />
            </AppShell>
          </ProtectedRoute>
        }
      />
      <Route
        path="/reels"
        element={
          <ProtectedRoute>
            <AppShell>
              <ReelsPage />
            </AppShell>
          </ProtectedRoute>
        }
      />
      <Route
        path="/notifications"
        element={
          <ProtectedRoute>
            <AppShell>
              <NotificationsPage />
            </AppShell>
          </ProtectedRoute>
        }
      />
      <Route
        path="/friends"
        element={
          <ProtectedRoute>
            <AppShell>
              <FriendsPage />
            </AppShell>
          </ProtectedRoute>
        }
      />
      <Route
        path="/u/:username"
        element={
          <AppShell>
            <ProfilePage />
          </AppShell>
        }
      />
      <Route
        path="/settings"
        element={
          <ProtectedRoute>
            <AppShell>
              <SettingsLayout />
            </AppShell>
          </ProtectedRoute>
        }
      >
        <Route index element={<ProfileSettingsPage />} />
        <Route path="account" element={<AccountSettingsPage />} />
        <Route path="appearance" element={<AppearanceSettingsPage />} />
      </Route>
      <Route
        path="/admin"
        element={
          <ProtectedRoute adminOnly>
            <AppShell>
              <AdminPage />
            </AppShell>
          </ProtectedRoute>
        }
      />
      <Route path="*" element={<NotFoundPage />} />
    </Routes>
  );
}
