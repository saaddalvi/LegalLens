# 02: Ask becomes a chat that saves Law conversations

**What to build:** a user asks a Query on Ask and gets the answer in a chat: their Query in a bubble on the right, the Stages and then the answer on the left, the question box at the foot. The Query and answer are saved as a new Law conversation with its own address, so refreshing or opening it on another device shows it again. Further Queries are added to the same conversation until the user presses "New question". Each Query is still answered on its own; understanding Follow-ups is ticket 03. See `../spec.md`, including its Storage, API, Limits and Interface decisions.

**Blocked by:** 01

**Status:** ready-for-agent

- [x] A first Query creates a conversation titled with it, and the address changes to the conversation's own without reloading or asking again.
- [x] A later Query is saved to the open conversation and appended below the earlier turns.
- [x] Opening a conversation's address shows its turns and lands on the latest one.
- [x] "New question" shows an empty box with the heading, Hindi offer and disclaimer, and the next Query starts a new conversation. So does the "Ask a question" link.
- [x] A link carrying a Query asks it as a new conversation at once, including after signing in, and refreshing afterwards does not ask it again.
- [x] Another user's conversation is a 404 to read or continue.
- [x] A failed, cancelled or unsaveable first Query leaves no conversation behind, and a failure offers "Try again".
- [x] A new Query cancels one still being answered.
- [x] A refused Query is saved as a turn, and its suggested reformulation is asked in the same conversation.
- [x] Without a database the streaming ask endpoint answers 503. The non-streaming one is unchanged and saves nothing.
- [x] Rate limits behave as before, and Ask does not count toward the Contract daily Query cap.
- [x] Deleting a user deletes their Law conversations.
- [x] "Edit question" and the answers kept in the browser tab are gone. Existing Ask screen tests that still apply are carried over.
- [x] UI work is done with the `impeccable` skill.
- [x] The guides that describe Ask, its API and the database are updated.
