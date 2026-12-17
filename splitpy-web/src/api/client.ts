import createClient, { type Middleware } from 'openapi-fetch'
import type { paths } from './schema'

export type ApiClient = ReturnType<typeof createClient<paths>>

export interface ApiClientOptions {
  getToken: () => string | null
  baseUrl?: string
  fetch?: (request: Request) => Promise<Response>
}

export function createApiClient({ getToken, baseUrl = '', fetch }: ApiClientOptions): ApiClient {
  const client = createClient<paths>({ baseUrl, fetch })
  const bearerToken: Middleware = {
    onRequest({ request }) {
      const token = getToken()
      if (token) {
        request.headers.set('Authorization', `Bearer ${token}`)
      }
      return request
    },
  }
  client.use(bearerToken)
  return client
}
