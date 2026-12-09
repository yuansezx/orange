#!/usr/bin/env node
/**
 * 单独 lint 一个非平台模块：`pnpm lint:module <name>`。
 *
 * 平台 `pnpm lint` = `eslint .`，而 ESLint 的文件遍历不下钻符号链接目录，
 * 所以 `src/features/<module>`（模块仓的目录链接）不在默认范围内。
 * 这里把模块路径显式交给同一份 flat config，供模块 CI / 本地手动检查。
 *
 * 只接受目录链接：平台自己的 feature 用 `pnpm lint`。
 */
import { lstat } from 'node:fs/promises'

import { ESLint } from 'eslint'

const name = process.argv[2]
if (!name || name === '..' || name.includes('/') || name.includes('\\')) {
  console.error('用法：pnpm lint:module <module>')
  process.exit(2)
}

const target = `src/features/${name}`

let stats
try {
  stats = await lstat(target)
} catch {
  console.error(`模块不存在：${target}`)
  process.exit(2)
}
if (!stats.isSymbolicLink()) {
  console.error(`${target} 不是目录链接；平台 feature 请用 pnpm lint。`)
  process.exit(2)
}

const eslint = new ESLint()
const results = await eslint.lintFiles([target])
const formatter = await eslint.loadFormatter('stylish')
const output = await formatter.format(results)
if (output) {
  process.stdout.write(output)
}

const errorCount = results.reduce((sum, result) => sum + result.errorCount, 0)
const warningCount = results.reduce((sum, result) => sum + result.warningCount, 0)
if (errorCount > 0) {
  console.error(`\n${name}：${errorCount} error(s)，${warningCount} warning(s)`)
  process.exit(1)
}
console.log(`${name}：lint 通过（${warningCount} warning(s)）`)
