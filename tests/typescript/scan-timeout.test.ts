import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { DocumentOCR } from '../../packages/passport-ocr/src/client'
import type { DocumentOCROptions } from '../../packages/passport-ocr/src/types'

const image = Buffer.from('image')
const scanned = { status: 'success', documentType: 'passport', pageType: 'passport_biodata', errors: [] }
const client = (options: DocumentOCROptions = {}) =>
  new DocumentOCR({ mode: 'http', endpoint: 'https://ocr.example', ...options })
const json = (status: number, body: unknown) => Response.json(body, { status })

/** Answers each request with the next reply (the last one repeats), after `delayMs`, unless aborted first. */
function stubServer(replies: Array<() => Response>, delayMs = 0) {
  let calls = 0
  const fetchMock = vi.fn((_url: string, init?: RequestInit) => new Promise<Response>((resolve, reject) => {
    const reply = replies[Math.min(calls++, replies.length - 1)]
    const timer = setTimeout(() => {
      try { resolve(reply()) } catch (error) { reject(error) }
    }, delayMs)
    init?.signal?.addEventListener('abort', () => { clearTimeout(timer); reject(init.signal!.reason) })
  }))
  vi.stubGlobal('fetch', fetchMock)
  return fetchMock
}

async function settle(call: Promise<unknown>) {
  const start = Date.now()
  const done = call.then(() => 'ok', (error: Error) => error.message)
    .then((outcome) => ({ outcome, seconds: Math.floor((Date.now() - start) / 1000) }))
  await vi.runAllTimersAsync()
  return done
}

describe('scan time limit', () => {
  beforeEach(() => vi.useFakeTimers())
  afterEach(() => { vi.useRealTimers(); vi.unstubAllGlobals() })

  it('waits for a 35 s scan instead of abandoning and repeating it', async () => {
    const server = stubServer([() => json(200, scanned)], 35_000)
    expect(await settle(client().scan(image))).toEqual({ outcome: 'ok', seconds: 35 })
    expect(server).toHaveBeenCalledTimes(1)
  })

  it('does not repeat a scan that used the whole server limit', async () => {
    const server = stubServer([() => json(504, { error: 'SCAN_TIMEOUT' })], 60_000)
    for (const call of [
      () => client().scan(image), () => client().scanBatch([image]), () => client().scanDocument([image]),
    ]) {
      server.mockClear()
      expect(await settle(call())).toEqual({ outcome: 'SCAN_TIMEOUT', seconds: 60 })
      expect(server).toHaveBeenCalledTimes(1)
    }
  })

  it.each([
    ['a gateway 504 page', () => new Response('<h1>504 Gateway Time-out</h1>', { status: 504 })],
    ['a gateway 504 JSON body', () => json(504, { error: 'upstream timed out' })],
    ['a 503', () => json(503, { error: 'MODEL_INIT_FAILED' })],
    ['a 500', () => json(500, { error: 'INTERNAL_ERROR' })],
    ['a 408', () => json(408, {})],
    ['a 429', () => json(429, {})],
    ['a dropped connection', () => { throw new TypeError('fetch failed') }],
  ])('still retries %s', async (_name, failure) => {
    const server = stubServer([failure, () => json(200, scanned)])
    expect((await settle(client().scan(image))).outcome).toBe('ok')
    expect(server).toHaveBeenCalledTimes(2)
  })

  it.each([{ retries: 1 }, { retries: 1, timeoutMs: 90_000 }])('keeps retrying SCAN_TIMEOUT with explicit %o', async (options) => {
    const server = stubServer([() => json(504, { error: 'SCAN_TIMEOUT' })])
    expect((await settle(client(options).scan(image))).outcome).toBe('SCAN_TIMEOUT')
    expect(server).toHaveBeenCalledTimes(2)
  })

  it('applies an explicit timeoutMs to scans, with the default retries', async () => {
    const server = stubServer([() => json(200, scanned)], 35_000)
    const { outcome, seconds } = await settle(client({ timeoutMs: 10_000 }).scan(image))
    expect({ outcome, seconds }).toEqual({ outcome: 'OCR request timed out after 10000ms', seconds: 31 })
    expect(server).toHaveBeenCalledTimes(3)

    const gone = stubServer([() => json(504, { error: 'SCAN_TIMEOUT' })])
    await settle(client({ timeoutMs: 90_000 }).scan(image))
    expect(gone).toHaveBeenCalledTimes(3)
  })

  it.each([
    ['documents', (ocr: DocumentOCR) => ocr.documents(), 3],
    ['job', (ocr: DocumentOCR) => ocr.job('a'), 3],
    ['deleteJob', (ocr: DocumentOCR) => ocr.deleteJob('a'), 3],
    ['enqueueJob', (ocr: DocumentOCR) => ocr.enqueueJob([image]), 1],
  ])('keeps the 30 s limit for %s', async (_name, call, attempts) => {
    const server = stubServer([() => json(200, {})], 120_000)
    expect((await settle(call(client()))).outcome).toBe('OCR request timed out after 30000ms')
    expect(server).toHaveBeenCalledTimes(attempts)
  })
})
