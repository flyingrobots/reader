#!/usr/bin/env node
// Stand in for the fixture executable and Playwright at the smoke test's two existing boundaries.
require('../jail_guard.cjs');
const {EventEmitter} = require('node:events');
const http = require('node:http');
const {setImmediate} = require('node:timers/promises');
const fault = process.env.PREFIX_FAULT;

if (require.main === module) {
  const server = http.createServer((req, res) => {
    const seen = req.method === 'POST' && req.url === '/api/seen';
    res.writeHead(seen ? Number(process.env.PREFIX_SEEN_STATUS) : 200).end();
  });
  server.listen(0, '127.0.0.1', () => {
    console.log(JSON.stringify({url: 'http://127.0.0.1:' + server.address().port}));
  });
  process.once('SIGTERM', () => {
    server.close(() => console.error('fixture closed'));
    server.closeAllConnections();
  });
  // Bound the lifetime even if the smoke test crashes before cleanup.
  setTimeout(() => process.exit(2), 5000).unref();
}

class Page extends EventEmitter {
  async goto(url) {
    this.base = new URL('.', url);
    this.emit('request', {url: () => new URL('assets/app.mjs', this.base).href});
  }

  async waitForSelector(selector) {
    if (selector === '#home-title') console.error('library visible');
    if (selector === '#article h1') console.error('heading visible');
  }

  waitForResponse(matches) {
    return new Promise((resolve, reject) => {
      this.on('response', response => { if (matches(response)) resolve(response); });
      this.once('timeout', () => reject(new Error('synthetic response timeout')));
    });
  }

  async reload() {
    const requests = fault === 'lookalikes'
      ? [['api/seen-more', 'POST'], ['api/seen?other', 'POST'], ['api/seen', 'GET']]
      : fault === 'missing' ? [] : [['api/seen', 'POST']];
    for (const [path, method] of requests) {
      const url = new URL(path, this.base).href;
      const request = {url: () => url, method: () => method};
      this.emit('request', request);
      const response = await fetch(url, {method});
      this.emit('response', {request: () => request, url: () => url, status: () => response.status});
    }
    this.emit('timeout');
    await setImmediate(); // A missing response rejects while navigation is still pending.
  }
}

exports.chromium = {
  launch: async () => ({
    newPage: async () => new Page(),
    close: async () => {
      console.error('browser closed');
      if (fault === 'close') throw new Error('synthetic close failure');
    },
  }),
};
