/**
 * Asks the Python solver on the reader's own computer to run with their locks held still.
 * The site itself has no such server and answers with a page or an empty 404, so anything
 * that is not JSON means nobody is there; a JSON error is the solver's own and is shown as it is.
 */
export async function askLocalSolver<T>(server: string, request: object): Promise<T> {
  const absent = new Error(
    `No solver answered. Runs work only on your own computer: start uv run ${server}, then open this page from npm run dev.`,
  )
  let response: Response
  let body: T & { error?: string }
  try {
    response = await fetch('/api/exploit', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(request),
    })
    body = await response.json()
  } catch {
    throw absent
  }
  if (!response.ok) throw body?.error ? new Error(body.error) : absent
  return body
}
