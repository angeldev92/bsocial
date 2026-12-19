# Data Deletion

**Version 2026-12-20**

## Deleting your account

Settings → Account → Delete account. You type your username to confirm, and it
happens immediately. The same path is used whether you signed up with a password
or with Facebook.

What is erased: your email, your display name, your password hash or your link to
Facebook, your profile fields, your photo and cover, your sessions, your saved
posts, your blocks, and your second factor. Your posts and messages stay attached
to a nameless account so other people's conversations do not break, and nothing
in them points at you any more.

What stays: the audit record of moderation decisions about the account, because
it is the record of a decision and not of a person, and the operator's backups
until they roll over within 30 days.

## If you signed in with Facebook

Removing Bsocial from your Facebook apps sends Facebook's deletion callback to
this server. We verify the signature with the app secret, unlink the account and
erase it exactly as above, and return a confirmation code and a status URL.

## Asking instead

If you cannot sign in, write to the operator named on the About page from the
address on the account. You get an answer within 30 days, and the deletion itself
within 30 days of confirming it is you.
