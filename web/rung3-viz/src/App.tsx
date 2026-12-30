/**
 * `/mini-drawmaha`, `/learn` and `/play` (and `/rung3`, where the app is
 * built): the mini-drawmaha write-up and two tools, one app. Each address is a
 * page of its own under the site's top bar: the write-up (`ui/WriteUp.tsx`),
 * Learn, the strategy at every spot in the solver page's frame
 * (`ui/LearnTab.tsx`), and Play, a hand against the frozen strategy with a
 * coach (`ui/PlayPanel.tsx`). Vercel rewrites the three paths to this page, so
 * the view is read from the path as well as the hash (`learn.ts`), and Learn's
 * view and strategy live in the hash so any of them can be linked to.
 */

import { useEffect, useState } from 'react'
import { flushSync } from 'react-dom'

import { useSession } from './deals'
import { type PageView, type TabId, addressOf, parseLocation } from './learn'
import { LearnTab } from './ui/LearnTab'
import { PackBoundary } from './ui/PackBoundary'
import { PlayPanel } from './ui/PlayPanel'
import { type Surface, Footer, TopBar } from './ui/site'
import { WriteUp } from './ui/WriteUp'

/** Each view's window title, and the place in the top bar it lights. */
const VIEWS: Record<TabId, { title: string; here: Surface }> = {
  research: { title: 'Mini-drawmaha, solved', here: 'research' },
  learn: { title: 'Learn', here: 'solver' },
  play: { title: 'Play the solver', here: 'play' },
}

/** Out: the view the address names now. */
const here = () => parseLocation(location.pathname, location.hash)

/** Out: the page: the top bar, the view the address names, and the footer. */
export default function App() {
  const [page, setPage] = useState<PageView>(here)
  const { tab } = page
  // The session lives here so a look at another view does not end a hand.
  const [session, setSession, pack] = useSession()

  // A link to #play, #learn/... or a chapter is a hash change with no reload;
  // a hash that names no view keeps the path's. The browser scrolls within a
  // view; between two views it cannot, since the next is not drawn yet. So a
  // press on a link notes in its history entry how far down the page was, and
  // the next view, once drawn, opens there on a Back, at its chapter if the
  // hash names one, and else at its top.
  useEffect(() => {
    const onMove = () => {
      const next = here()
      flushSync(() => setPage(next))
      if (next.tab === tab) return
      const top: number | undefined = history.state?.top
      const chapter = document.getElementById(location.hash.slice(1))
      if (top === undefined && chapter) chapter.scrollIntoView({ behavior: 'instant' })
      else scrollTo({ top: top ?? 0, behavior: 'instant' })
    }
    const onPress = (e: MouseEvent) => {
      if ((e.target as Element).closest('a[href]')) history.replaceState({ top: scrollY }, '')
    }
    document.addEventListener('click', onPress, true)
    addEventListener('hashchange', onMove)
    addEventListener('popstate', onMove)
    return () => {
      document.removeEventListener('click', onPress, true)
      removeEventListener('hashchange', onMove)
      removeEventListener('popstate', onMove)
    }
  }, [tab])

  // A chapter's address opened from elsewhere: the browser looked for the
  // chapter before the page was drawn, and on a Back it may have looked for the
  // old place too early as well. A reload is left to the browser.
  useEffect(() => {
    const [entry] = performance.getEntriesByType('navigation') as PerformanceNavigationTiming[]
    if (entry?.type === 'navigate') document.getElementById(location.hash.slice(1))?.scrollIntoView({ behavior: 'instant' })
    else if (entry?.type === 'back_forward' && history.state?.top !== undefined) scrollTo({ top: history.state.top, behavior: 'instant' })
  }, [])

  useEffect(() => {
    document.title = `${VIEWS[tab].title} · Drawmaha Solver`
  }, [tab])

  /** In: a view. Out: nothing; shows it and names it in the address, replacing rather than pushing: a switch is not a step to go back through. */
  const show = (next: PageView) => {
    setPage(next)
    history.replaceState(history.state, '', addressOf(location.pathname, next))
  }

  return (
    <>
      <TopBar here={VIEWS[tab].here} />
      <main className={`wrap rung3 on-${tab}`}>
        {tab === 'research' ? (
          <WriteUp />
        ) : tab === 'learn' ? (
          <LearnTab view={page.view} strategy={page.strategy} onView={(view) => show({ ...page, view })} onStrategy={(strategy) => show({ ...page, strategy })} />
        ) : (
          <PackBoundary>
            <PlayPanel session={session} setSession={setSession} pack={pack} />
          </PackBoundary>
        )}
      </main>
      <Footer />
    </>
  )
}
