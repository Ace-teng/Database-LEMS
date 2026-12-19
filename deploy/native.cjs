// npm can silently skip an optional platform package on a network timeout.
const fs = require('node:fs')
const { execFileSync } = require('node:child_process')
const { createHash } = require('node:crypto')
const path = 'node_modules/@rolldown/binding-linux-' + process.arch + '-musl'
if (!fs.existsSync(path + '/package.json')) {
  const { resolved, integrity } = require('./package-lock.json').packages[path]
  const bytes = execFileSync('wget', ['-T', '30', '-t', '3', '-O', '-', resolved], {maxBuffer: 64 * 1024 ** 2})
  if ('sha512-' + createHash('sha512').update(bytes).digest('base64') !== integrity)
    throw Error('Rolldown checksum mismatch')
  fs.mkdirSync(path, {recursive: true})
  execFileSync('tar', ['xzf', '-', '--strip-components=1', '-C', path], {input: bytes})
}
