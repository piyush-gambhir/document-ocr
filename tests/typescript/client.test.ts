import { afterEach, describe, it, expect, vi } from 'vitest'
import { DocumentOCR } from '../../packages/passport-ocr/src/client'

describe('DocumentOCR client', () => {
  afterEach(() => {
    vi.restoreAllMocks()
    vi.unstubAllGlobals()
  })

  it('throws if http mode has no endpoint', () => {
    expect(() => new DocumentOCR({ mode: 'http' })).toThrow('endpoint is required')
  })

  it('throws if lambda mode has no functionName', () => {
    expect(() => new DocumentOCR({ mode: 'lambda' })).toThrow('functionName is required')
  })

  it.each([-1, 0.5, NaN, Infinity])('rejects invalid retry count %s', (retries) => {
    expect(() => new DocumentOCR({ retries })).toThrow('retries must be a non-negative integer')
  })

  it.each([0, -1, NaN, Infinity, 2 ** 31])('rejects invalid timeout %s', (timeoutMs) => {
    expect(() => new DocumentOCR({ timeoutMs })).toThrow('timeoutMs must be between')
  })

  it('warns if endpoint is provided in local mode', () => {
    const warnSpy = vi.spyOn(console, 'warn').mockImplementation(() => {})
    const client = new DocumentOCR({ endpoint: 'http://localhost:8000' })
    expect(client).toBeDefined()
    expect(warnSpy).toHaveBeenCalledWith(
      expect.stringContaining('endpoint is ignored in local mode'),
    )
  })

  it('does not warn when endpoint is provided in http mode', () => {
    const warnSpy = vi.spyOn(console, 'warn').mockImplementation(() => {})
    const client = new DocumentOCR({ mode: 'http', endpoint: 'http://localhost:8000' })
    expect(client).toBeDefined()
    expect(warnSpy).not.toHaveBeenCalled()
  })
})
