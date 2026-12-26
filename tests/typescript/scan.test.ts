import { afterEach, describe, it, expect } from 'vitest'
import { createServer, type Server } from 'node:http'
import type { AddressInfo } from 'node:net'
import { DocumentOCR } from '../../packages/passport-ocr/src/client'










type Responder = (count: number) => {
  status: number
  body: unknown
  delayMs?: number
}

interface TestServer {
  url: string
  requestCount: () => number
  paths: string[]
  close: () => Promise<void>
}

function startServer(responder: Responder): Promise<TestServer> {
  let count = 0
  const paths: string[] = []
  const timers = new Set<ReturnType<typeof setTimeout>>()
  const server: Server = createServer((req, res) => {
    count += 1
    paths.push(req.url ?? '')
    const thisCount = count

    req.resume()
    req.on('end', () => {
      const { status, body, delayMs = 0 } = responder(thisCount)
      const send = () => {
        res.writeHead(status, { 'Content-Type': 'application/json' })
        res.end(JSON.stringify(body))
      }
      if (delayMs > 0) timers.add(setTimeout(send, delayMs))
      else send()
    })
  })

  return new Promise((resolve, reject) => {
    server.on('error', reject)
    server.listen(0, '127.0.0.1', () => {
      const { port } = server.address() as AddressInfo
      resolve({
        url: `http://127.0.0.1:${port}`,
        requestCount: () => count,
        paths,
        close: () =>
          new Promise<void>((res) => {
            for (const timer of timers) clearTimeout(timer)
            server.closeAllConnections?.()
            server.close(() => res())
          }),
      })
    })
  })
}

function successBody(overrides: Record<string, unknown> = {}) {
  return {
    status: 'success',
    documentType: 'passport',
    pageType: 'passport_biodata',
    confidence: 0.9,
    fields: {
      surname: 'KUMAR',
      givenNames: 'RAJ',
      fullName: 'RAJ KUMAR',
      passportNumber: 'J1234567',
      nationality: 'IND',
      dateOfBirth: '1990-05-20',
      sex: 'M',
      expiryDate: '2030-05-20',
      issueDate: null,
      placeOfBirth: null,
      countryCode: 'IND',
    },
    mrzRaw: null,
    mrzValid: true,
    lowConfidence: false,
    unsupportedReason: null,
    identifierValid: null,
    missingRequiredFields: [],
    backPageFields: null,
    panFields: null,
    aadhaarFields: null,
    drivingLicenceFields: null,
    voterIdFields: null,
    nregaJobCardFields: null,
    nprLetterFields: null,
    probeText: [],
    errors: [],
    warnings: [],
    processingMs: 120,
    ...overrides,
  }
}

describe('DocumentOCR.scan (http mode, real server)', () => {
  let servers: TestServer[] = []

  afterEach(async () => {
    await Promise.all(servers.map((s) => s.close()))
    servers = []
  })

  async function withServer(responder: Responder): Promise<TestServer> {
    const s = await startServer(responder)
    servers.push(s)
    return s
  }

  it('returns the parsed scan result on success', async () => {
    const server = await withServer(() => ({ status: 200, body: successBody() }))
    const client = new DocumentOCR({ mode: 'http', endpoint: server.url })

    const result = await client.scan(Buffer.from('fake-image-bytes'))

    expect(result.status).toBe('success')
    expect(result.documentType).toBe('passport')
    expect(result.fields?.passportNumber).toBe('J1234567')

    expect(result.panFields).toBeNull()
    expect(result.aadhaarFields).toBeNull()
    expect(server.requestCount()).toBe(1)
  })

  it('retries on 5xx and then succeeds', async () => {

    const server = await withServer((count) =>
      count === 1
        ? { status: 503, body: { error: 'TEMPORARILY_UNAVAILABLE' } }
        : { status: 200, body: successBody() },
    )
    const client = new DocumentOCR({ mode: 'http', endpoint: server.url, retries: 2 })

    const result = await client.scan(Buffer.from('fake-image-bytes'))

    expect(result.status).toBe('success')
    expect(server.requestCount()).toBe(2)
  })

  it('returns the failure body on 422 without throwing or retrying', async () => {
    const server = await withServer(() => ({
      status: 422,
      body: successBody({
        status: 'failure',
        mrzValid: false,
        errors: ['LOW_CONFIDENCE_EXTRACTION'],
      }),
    }))
    const client = new DocumentOCR({ mode: 'http', endpoint: server.url, retries: 2 })

    const result = await client.scan(Buffer.from('fake-image-bytes'))

    expect(result.status).toBe('failure')
    expect(result.errors).toContain('LOW_CONFIDENCE_EXTRACTION')

    expect(server.requestCount()).toBe(1)
  })

  it.each([400, 401, 403, 404, 413])('does not retry a definitive %i rejection', async (status) => {
    const server = await withServer(() => ({
      status,
      body: { error: 'INVALID_CONTENT_TYPE' },
    }))
    const client = new DocumentOCR({ mode: 'http', endpoint: server.url, retries: 2 })

    await expect(client.scan(Buffer.from('fake-image-bytes'))).rejects.toThrow(
      'INVALID_CONTENT_TYPE',
    )
    expect(server.requestCount()).toBe(1)
  })

  it.each([408, 429, 503])('retries transient %i errors regardless of message text', async (status) => {
    const server = await withServer((count) => count === 1
      ? { status, body: { error: 'upstream request 400422 is unavailable' } }
      : { status: 200, body: successBody() })
    const client = new DocumentOCR({ mode: 'http', endpoint: server.url, retries: 1 })

    await expect(client.scan(Buffer.from('image'))).resolves.toMatchObject({ status: 'success' })
    expect(server.requestCount()).toBe(2)
  })

  it('rejects transport validation errors on 422 instead of returning them as scan results', async () => {
    const server = await withServer(() => ({ status: 422, body: { detail: 'Missing image' } }))
    const client = new DocumentOCR({ mode: 'http', endpoint: server.url })

    await expect(client.scan(Buffer.from('image'))).rejects.toThrow('Missing image')
    expect(server.requestCount()).toBe(1)
  })

  it('accepts an endpoint with a trailing slash', async () => {
    const server = await withServer(() => ({ status: 200, body: successBody() }))
    const client = new DocumentOCR({ mode: 'http', endpoint: `${server.url}/` })

    await client.scan(Buffer.from('image'))
    expect(server.paths).toEqual(['/scan'])
  })

  it('applies the scan timeout to remote image downloads', async () => {
    const server = await withServer(() => ({ status: 200, body: successBody(), delayMs: 500 }))
    const client = new DocumentOCR({ mode: 'http', endpoint: server.url, retries: 0, timeoutMs: 50 })

    await expect(client.scan(`${server.url}/image.jpg`)).rejects.toThrow(/timed out/)
    expect(server.paths).toEqual(['/image.jpg'])
  })

  it('aborts via timeout and rejects when the server is too slow', async () => {


    const server = await withServer(() => ({
      status: 200,
      body: successBody(),
      delayMs: 500,
    }))
    const client = new DocumentOCR({
      mode: 'http',
      endpoint: server.url,
      retries: 0,
      timeoutMs: 50,
    })

    await expect(client.scan(Buffer.from('fake-image-bytes'))).rejects.toThrow()
  })
})
