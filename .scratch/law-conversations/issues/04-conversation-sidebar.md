# 04: Open and delete past Law conversations

**What to build:** Ask shows a sidebar of the user's Law conversations, newest first and titled by their first Query, under "New question". The user can open one and carry on, or delete it after confirming. On a phone the sidebar is a drawer. See `../spec.md`.

**Blocked by:** 02

**Status:** ready-for-agent

- [x] The sidebar lists only the signed-in user's Law conversations, newest first, with the open one marked. Contract conversations are not in it.
- [x] A new conversation appears in the list once its first answer arrives, and continuing an old one moves it to the top.
- [x] Choosing one opens it at its address. Switching mid-answer cancels that answer and saves nothing.
- [x] Deleting asks for confirmation. Deleting the open conversation leaves the user on an empty new question.
- [x] Another user's conversation is a 404 to delete.
- [x] Below 64rem the sidebar is a drawer.
- [x] Focus stays somewhere sensible after deleting and after "New question".
- [x] UI work is done with the `impeccable` skill.
- [x] The API guide covers the list and delete endpoints.
