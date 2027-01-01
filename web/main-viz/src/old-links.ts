/**
 * Addresses shared before the solver and research pages took over `/solver` and `/research`. Each function reads
 * a hash and says where it means now; the server never sees a hash, so the pages have to answer for them.
 */

/**
 * In: a hash that arrived at `/solver`. Out: the range explorer's address for it, or null when it is this page's
 * own. The explorer lived at `/solver` and wrote `#mini/range/tabular`, `#mini/versus/deep-pi` or `#full/range`.
 */
export const explorerAddress = (hash: string): string | null => (/^#(mini|full)(\/|$)/.test(hash) ? `/explorer${hash}` : null)

/**
 * In: a hash that arrived at `/research`. Out: the write-up's address for it, or null. Until 2026-12-23 the rung-3
 * app was at `/research`, with its chapters (`#ch-05`) and tabs (`#play`, `#learn/versus/deep-pi`).
 */
export const writeUpAddress = (hash: string): string | null => (/^#(ch-\d+|(research|learn|play)(\/|$))/.test(hash) ? `/mini-drawmaha${hash}` : null)

/**
 * In: an address, or null. Out: a promise that settles at once for null; for an address the page is replaced by it, with no page-change animation,
 * and the promise never settles, so nothing after an `await` of this runs on a page that is being left.
 */
export function leaveFor(address: string | null): Promise<void> {
  if (address === null) return Promise.resolve()
  // an old address being sent on is not a page change to watch: the page it leaves was never shown
  addEventListener('pageswap', (e) => e.viewTransition?.skipTransition(), { once: true })
  location.replace(address)
  return new Promise(() => {})
}
