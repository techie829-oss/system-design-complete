# Merge a campus feed

Riya follows two classmates and a campus bulletin account. See how a feed can avoid copying every bulletin to every student while still honoring a block that arrives between page requests.

## Run locally

Open a terminal in this folder with Node.js 18 or newer. This command-line simulation needs no external packages, database or network.

```sh
node app.js --demo
node app.js --test
```

Compare the printed IDs with these expected results.

```text
Inbox IDs 1, 3, 5
First page 6, 5
After block 2, 1
Refresh 7, 6
PASS feed
```

## Trace the merge

`publish(author, text, visibility)` assigns an increasing ID. Ordinary posts copy IDs into follower inboxes. Campus bulletins stay in one author timeline. `page(viewer, limit, cursor)` unions candidate IDs, sorts newest first and checks visibility before returning any text.

The first page ends at 5. Its cursor is a signed boundary bound to Riya. The next request considers only smaller IDs. Post 4 is private and the author of 3 has blocked Riya. The reader fills both slots from older candidates. The new post 7 appears only on refresh. This preserves pagination order while applying current access rules.

## Limits and practice

The sample assumes follows are established before publishing. It scans candidate history in memory and regenerates the signing key on restart. Production systems need indexed timelines, durable ordering and key rotation. A cursor cannot erase a post already read.

1. Publish two new bulletins between requests. Verify the next page still contains only IDs below 5.
2. Add an unfollow method. Leave old inbox entries in place and confirm that the read path hides them.
3. Replace the full sort with a merge of descending lists. Verify the existing duplicate and privacy tests still pass.
