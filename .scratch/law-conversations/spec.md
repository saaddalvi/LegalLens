# Law conversations: Follow-ups on Ask

Status: ready-for-agent

## Problem Statement

On Ask, every Query is answered on its own. A user who reads an answer about bail and then asks "what about for a minor?" gets an answer to those five words: nothing that decides or writes the answer knows what came before. The user has to restate their whole situation every time.

Nothing is kept either. Answers live only in the browser tab, so a user cannot come back tomorrow, or on their phone, to what they asked.

## Solution

Ask becomes a chat that keeps **Law conversations** (see the glossary). The user asks a Query, reads the answer, and asks a **Follow-up** right under it. LegalLens understands what the Follow-up refers to and answers that.

Each Law conversation starts with its first Query, is titled with it, has its own address, and is answered with only its own earlier turns as context. "New question" starts a fresh one that remembers nothing. Past conversations are saved to the user's account and listed in a sidebar, newest first.

The page looks and behaves like the Contract chat the user may already know: their Query in a bubble on the right, the answer on the left, and the question box fixed at the bottom.

## User Stories

### Follow-ups

1. As a user, I want to ask a Follow-up like "what about for a minor?" and get an answer about the thing I meant, so that I don't have to repeat myself.
2. As a user, I want a Follow-up to search the statutes for what I actually mean, so that its Citations are to the right Provisions.
3. As a user, I want the web search behind a Follow-up to look for what I actually mean, so that the web sources are on topic.
4. As a user, I want a Follow-up that depends on something an earlier answer said ("what is the punishment for the second one?") to be understood, so that I can dig into an answer.
5. As a user, I want to see my own words in the conversation, not a rewritten version of them, so that I recognise what I asked.
6. As a user, I want to be shown that my Follow-up is being understood as one of the Stages, so that I know why it takes a moment longer.
7. As a user, I want a Follow-up still answered if working out its meaning fails, so that a passing fault does not cost me the answer.
8. As a Hindi-speaking user, I want to ask Follow-ups in Hindi and be answered in Hindi, so that I can use my own language throughout.
9. As a user who switches between English and Hindi mid-conversation, I want each answer in the language of that Query.
10. As a user, I want every Follow-up answer to carry its Citations, Trust label and disclaimer, so that I can trust it as much as the first answer.
11. As a user, I want a Hallucinated citation in a Follow-up answer caught just as in any other answer.

### Starting and continuing

12. As a user, I want everything I type under an answer to belong to that conversation, so that I never have to say whether it is a Follow-up.
13. As a user, I want a "New question" button that starts fresh, so that a new topic doesn't get mixed up with the last one.
14. As a user, I want a new conversation to know nothing of my other conversations, so that "that" never refers to something from a different one.
15. As a user clicking "Ask a question", I want an empty question box, not my last conversation, because my next question is usually unrelated.
16. As a user on an empty question box, I want to be told I can ask in Hindi.
17. As a user following a link such as an example on the landing page or "ask about this Provision", I want the question asked straight away.
18. As a user who arrived by such a link, I want refreshing the page to show the same conversation, not ask the question again.
19. As a signed-out visitor following such a link, I want to be asked to sign in and then get my question answered.

### Reading a conversation

20. As a user, I want my Queries on the right and answers on the left, so that it reads like a chat.
21. As a user, I want the question box to stay at the bottom while only the messages scroll.
22. As a user, I want the page to scroll to my new Query when I send it.
23. As a user, I want Enter to send and Shift+Enter to add a new line.
24. As a user, I want to see the Stages while my answer is being worked on.
25. As a user, I want an answer's sources folded behind a button that counts them, so that the conversation stays easy to read and I can still check every claim.
26. As a user, I want to be warned that a folded Citation is repealed, so that I don't miss it.
27. As a user, I want a Provision named in an answer to take me to its Citation.
28. As a user, I want to copy any answer in the conversation.

### Past conversations

29. As a user, I want my Law conversations saved to my account, so that I can find them on another device.
30. As a user, I want them listed newest first and titled by my first question, so that I can find an old one.
31. As a user, I want continuing an old conversation to move it to the top of the list.
32. As a user, I want each conversation to have its own address, so that refreshing, going back or bookmarking brings me to the same one.
33. As a user opening a saved conversation, I want to land on its latest Query, so that I carry on where I left off.
34. As a user, I want to delete a conversation after confirming, so that I can clear out ones I no longer need.
35. As a user, I want my conversations to be deleted when my account is.
36. As a user, I want nobody else to be able to read, continue or delete my conversations.

### Refusals, failures and limits

37. As a user, I want a Follow-up that asks for personal advice ("so should I sue them?") refused like any other, so that the rules don't change mid-conversation.
38. As a user, I want a short Follow-up that would look off topic on its own not to be refused as an Out-of-scope query.
39. As a user whose Query was refused, I want to press the suggested reformulation and have it asked in the same conversation.
40. As a user, I want a refused Query to stay in the conversation, so that the thread makes sense when I come back to it.
41. As a user, I want a failed answer to offer "Try again" without losing the conversation.
42. As a user whose first Query failed or who left before it was answered, I don't want an empty conversation left in my list.
43. As a user who sends a new Query while one is still being answered, I want the earlier one dropped.
44. As a user, I want a clear "service unavailable" message when my conversation cannot be saved, rather than an answer that later disappears.
45. As a user who has asked too many questions, I want to be told when I can ask again, with each Follow-up counting as one question.
46. As a user whose session has expired, I want to sign in again and come back to my conversation.

### Phones and accessibility

47. As a user on a phone, I want the conversation list in a drawer, and the conversation and question box to fit my screen.
48. As a screen reader user, I want to be told when my answer has arrived.
49. As a keyboard user, I want focus to stay somewhere sensible when I send, start a new question or delete a conversation.

## Implementation Decisions

### Storage

- Law conversations get their own two tables, one for conversations (owner, title, created, last updated) and one for their saved Queries and answers, in the same shape Contract conversation messages use. They are added by one new migration, with nothing to backfill.
- Deleting a user deletes their conversations, and deleting a conversation deletes its messages, by cascade.
- The title is made from the first Query the same way Contract conversation titles are.
- Every read and write is filtered by the signed-in user's id.
- A conversation is created by its first Query, in the same transaction as that Query and its answer. A failed or cancelled answer saves nothing.

### API

- The streaming ask endpoint takes the Query and an optional conversation id. Without an id it starts a new conversation. It sends a `conversation` event (id and title) before the `answer` event. An id that is not this user's gets 404.
- New endpoints list the user's Law conversations (newest first), return one conversation's turns (oldest first), and delete one. Another user's conversation is a 404, so its existence is not revealed.
- The non-streaming ask endpoint is unchanged and stateless: no conversation id, nothing saved. The evaluation keeps working through it and the existing answering interface.
- The streaming ask endpoint and the conversation endpoints answer 503 when there is no database or it cannot be reached. A failure to save is a failed answer. There is no answer-without-saving mode.

### Answering

- The existing answering module for Ask is extended to take a conversation's history, rather than a second module being written beside it.
- The model is given the last 10 turns of the open conversation.
- The scope check sees the history for a Follow-up. A first Query is classified exactly as today.
- Right after the scope check, and only when there are earlier turns, one model call turns the Query and the history into a standalone Query in the Query's language. It needs wording for Law conversations, since the existing rewrite is written for Contracts. It has its own Stage, labelled as in Contract conversations. If it fails, the original Query is used.
- The standalone Query drives retrieval (including the match on a named Provision), the Grader and the Fallback. The user's own wording is what is saved, shown and passed to generation, alongside the history.
- The Fallback searching with the standalone Query differs from Contract conversations. ADR 0006 keeps Contract text off the web, and a Law conversation has none. ADR 0006 still applies unchanged to Contract conversations.
- Earlier turns and the Query are treated as untrusted data in every prompt that includes them.
- The Citation check is unchanged.
- The answer cache is read and written only for a conversation's first Query, because a Follow-up's answer depends on its history. A cache hit is still saved as a new conversation.

### Limits and cancelling

- The existing per-minute and per-day rate limits are unchanged, and a Follow-up counts as one Query. Ask does not count toward the Contract daily Query cap. There is no cap on conversations.
- Leaving or switching mid-answer cancels it and saves nothing. A new Query in the same conversation cancels one in flight.

### Interface

- Ask has two addresses: the empty "new question" state at the address it has today, and one per conversation. "New question" goes to the first. After the first answer's `conversation` event, the address is replaced with the conversation's own without reloading. Both need sign-in.
- A link carrying a Query asks it as a new conversation at once, then the address is replaced the same way. Links that exist today keep working.
- The layout is the Contract chat's, with its parts shared between the two where they can be: sidebar of conversations (a drawer below 64rem), messages, and the question box. There are no tabs, since there is no Contract to show.
- The empty state has today's Ask heading, the Hindi offer and the disclaimer. It has no starter questions.
- The "Edit question" button and the answers kept in the browser tab are removed.
- All UI work is done with the `impeccable` skill, following the design and product documents.

## Testing Decisions

A good test here checks what a user or an API client can observe: responses, streamed events, what is saved, what the fake model, Corpus and Fallback were given, and what appears on screen. No tests of private helpers or of table layout.

Two seams, both already used in the repo:

1. **The HTTP API**, with a fake LLM, Corpus and Fallback and a real Postgres. Prior art: the Contract conversation endpoint tests and the ask-stream tests. Cases that matter most:
   - A Follow-up's retrieval, grading and web search receive the standalone Query, while the saved turn holds the user's own wording.
   - A first Query is not rewritten, and a failed rewrite still gets an answer.
   - A new conversation sees nothing from any other, and only the last 10 turns are given.
   - One user cannot read, continue or delete another's conversation.
   - A Follow-up whose text matches a cached first Query is answered afresh.
   - A failed, cancelled or unsaveable first Query leaves no conversation behind.
   - Without a database the streaming endpoint answers 503, and the non-streaming one still answers.
2. **The Ask screen**, rendered with Vitest and Testing Library against a fake backend. Prior art: the Contract conversation screen tests and the existing Ask screen tests, whose cases that still apply are carried over. Cases that matter most:
   - A Follow-up is sent with the open conversation's id and appended below the earlier turns.
   - After the first answer the address becomes the conversation's own, and the Query is not sent again.
   - "New question" shows an empty box, and the next Query is sent with no id.
   - The sidebar lists, opens and deletes conversations.

## Out of Scope

- Renaming or searching conversations, or titles written by the model.
- One list mixing Law conversations and Contract conversations.
- Moving a conversation between Ask and a Contract, or sharing one with another person.
- Starter questions on the empty Ask page.
- Answers that keep running after the user leaves.
- Streaming the answer token by token from the model.
- Any change to how Contract conversations behave.

## Further Notes

- The glossary already defines Conversation, Law conversation, Contract conversation and Follow-up.
- A Follow-up costs one more model call than a first Query.
- Answers a user has in a browser tab today are not moved into saved conversations.
- The guides that describe Ask and its API will need updating when this ships.
