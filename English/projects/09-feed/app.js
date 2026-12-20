'use strict';
const { createHmac, randomBytes } = require('node:crypto');
const assert = require('node:assert/strict');

class Feed {
  constructor(largeAuthors) {
    this.large = new Set(largeAuthors);
    this.following = new Map();
    this.followers = new Map();
    this.blocks = new Map();
    this.inboxes = new Map();
    this.timelines = new Map();
    this.posts = new Map();
    this.sequence = 0;
    this.secret = randomBytes(32);
  }

  follow(viewer, author) {
    if (!this.following.has(viewer)) this.following.set(viewer, new Set());
    if (!this.followers.has(author)) this.followers.set(author, new Set());
    this.following.get(viewer).add(author);
    this.followers.get(author).add(viewer);
  }

  block(person, other) {
    if (!this.blocks.has(person)) this.blocks.set(person, new Set());
    this.blocks.get(person).add(other);
  }

  publish(author, text, visibility = 'followers') {
    if (typeof text !== 'string' || !text.trim()) throw new Error('Empty post');
    if (!['followers', 'private'].includes(visibility)) throw new Error('Invalid visibility');
    const id = ++this.sequence;
    this.posts.set(id, { id, author, text, visibility });
    if (this.large.has(author)) {
      // One timeline entry regardless of audience size.
      if (!this.timelines.has(author)) this.timelines.set(author, []);
      this.timelines.get(author).push(id);
    } else if (visibility === 'followers') {
      for (const reader of this.followers.get(author) || []) {
        if (!this.inboxes.has(reader)) this.inboxes.set(reader, []);
        this.inboxes.get(reader).push(id);
      }
    }
    return id;
  }

  visible(viewer, post) {
    return post && post.visibility === 'followers' &&
      this.following.get(viewer)?.has(post.author) &&
      !this.blocks.get(post.author)?.has(viewer) &&
      !this.blocks.get(viewer)?.has(post.author);
  }

  // Bind an exclusive sequence boundary to the requesting viewer.
  cursor(viewer, before) {
    const signature = createHmac('sha256', this.secret)
      .update(JSON.stringify([viewer, before])).digest('base64url');
    return before + '.' + signature;
  }

  page(viewer, limit, cursor = null) {
    if (!Number.isInteger(limit) || limit < 1 || limit > 50) throw new Error('Bad limit');
    let before = this.sequence + 1;
    if (cursor !== null) {
      if (typeof cursor !== 'string') throw new Error('Bad cursor');
      before = Number(cursor.split('.')[0]);
      if (!Number.isSafeInteger(before) || before < 1 || this.cursor(viewer, before) !== cursor) {
        throw new Error('Bad cursor');
      }
    }
    const candidates = new Set(this.inboxes.get(viewer) || []);
    for (const author of this.following.get(viewer) || []) {
      for (const id of this.timelines.get(author) || []) candidates.add(id);
    }
    const ids = [...candidates].filter(id => id < before).sort((a, b) => b - a);
    const items = [];
    let more = false;
    for (const id of ids) {
      const post = this.posts.get(id);
      if (!this.visible(viewer, post)) continue;
      if (items.length === limit) {
        more = true;
        break;
      }
      items.push({ id, author: post.author, text: post.text });
    }
    return {
      items,
      next: more ? this.cursor(viewer, items.at(-1).id) : null
    };
  }
}

function sample() {
  const feed = new Feed(['campus']);
  for (const author of ['asha', 'campus', 'dev']) feed.follow('riya', author);
  feed.publish('asha', 'Reading list');
  feed.publish('campus', 'Library hours');
  feed.publish('dev', 'Study group');
  feed.publish('campus', 'Draft schedule', 'private');
  feed.publish('asha', 'Lab sheets');
  feed.publish('campus', 'Seminar');
  return feed;
}

function ids(page) { return page.items.map(item => item.id); }

function demo() {
  const feed = sample();
  const first = feed.page('riya', 2);
  console.log('Inbox IDs', feed.inboxes.get('riya').join(', '));
  console.log('First page', ids(first).join(', '));
  feed.publish('campus', 'New lecture');
  feed.block('dev', 'riya');
  console.log('After block', ids(feed.page('riya', 2, first.next)).join(', '));
  console.log('Refresh', ids(feed.page('riya', 2)).join(', '));
}

function test() {
  const feed = sample();
  assert.deepEqual(feed.inboxes.get('riya'), [1, 3, 5]);
  assert.deepEqual(feed.timelines.get('campus'), [2, 4, 6]);
  // Model overlap during a change of distribution mode.
  feed.inboxes.get('riya').push(6);
  const first = feed.page('riya', 2);
  assert.deepEqual(ids(first), [6, 5]);
  assert.deepEqual(ids(feed.page('riya', 2, first.next)), [3, 2]);
  feed.publish('campus', 'New lecture');
  feed.block('dev', 'riya');
  const second = feed.page('riya', 2, first.next);
  assert.deepEqual(ids(second), [2, 1]);
  assert.equal(second.next, null);
  assert.deepEqual(ids(feed.page('riya', 2)), [7, 6]);
  assert.throws(() => feed.page('dev', 2, first.next), /Bad cursor/);
  assert.throws(() => feed.page('riya', 2, first.next + 'x'), /Bad cursor/);
  assert.throws(() => feed.page('riya', 0), /Bad limit/);
  assert.throws(() => feed.publish('dev', '   '), /Empty post/);
  feed.block('riya', 'campus');
  assert.deepEqual(ids(feed.page('riya', 10)), [5, 1]);
  assert.deepEqual(ids(feed.page('new-user', 5)), []);
  console.log('PASS feed');
}

const mode = process.argv[2] || '--demo';
if (mode === '--demo') demo();
else if (mode === '--test') test();
else throw new Error('Use --demo or --test');
