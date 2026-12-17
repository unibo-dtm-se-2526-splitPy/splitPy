import { describe, expect, it } from 'vitest'
import { createApiClient } from '../api/client'

function recordingFetch() {
  const requests: Request[] = []
  const fetch = async (request: Request) => {
    requests.push(request)
    return Response.json({})
  }
  return { requests, fetch }
}

describe('API client', () => {
  it('rf02 sends the token as a bearer token', async () => {
    const { requests, fetch } = recordingFetch()
    const client = createApiClient({ baseUrl: 'http://api.test', getToken: () => 'abc', fetch })

    await client.GET('/api/v1/users/me')

    expect(requests[0].url).toBe('http://api.test/api/v1/users/me')
    expect(requests[0].headers.get('Authorization')).toBe('Bearer abc')
  })

  it('rf02 sends no authorization header without a token', async () => {
    const { requests, fetch } = recordingFetch()
    const client = createApiClient({ baseUrl: 'http://api.test', getToken: () => null, fetch })

    await client.POST('/api/v1/auth/login', { body: { email: 'anna@example.com', password: 'secret-password' } })

    expect(requests[0].headers.get('Authorization')).toBeNull()
  })

  it('rf02 reads the token again at every request', async () => {
    const { requests, fetch } = recordingFetch()
    let token: string | null = null
    const client = createApiClient({ baseUrl: 'http://api.test', getToken: () => token, fetch })

    await client.GET('/api/v1/groups')
    token = 'abc'
    await client.GET('/api/v1/groups')

    expect(requests[0].headers.get('Authorization')).toBeNull()
    expect(requests[1].headers.get('Authorization')).toBe('Bearer abc')
  })
})
