import {
  SEARCH_URL,
  htmlFetch,
  parseJobCards,
  jobageToTPR,
  minutesToTPR,
  stripInvisible,
  workTypeFlag,
  writeError,
  type JobCard,
} from "../helpers.js"

export interface SearchOpts {
  query?: string
  location: string
  jobage: number
  jobageMinutes?: number
  remote?: string // "remote" | "hybrid" | "onsite"
  page: number
  limit?: number
  format: "json" | "table" | "plain"
}

function buildUrl(opts: SearchOpts, pageNumber: number): string {
  const params = new URLSearchParams()
  if (opts.query) params.set("keywords", opts.query)
  if (opts.location) params.set("location", opts.location)
  const tpr = opts.jobageMinutes !== undefined ? minutesToTPR(opts.jobageMinutes) : jobageToTPR(opts.jobage)
  if (tpr) params.set("f_TPR", tpr)
  const wt = workTypeFlag(opts.remote)
  if (wt) params.set("f_WT", wt)
  params.set("start", String((pageNumber - 1) * 10))
  return `${SEARCH_URL}?${params.toString()}`
}

function renderTable(cards: JobCard[]): string {
  if (cards.length === 0) return "No results."
  const rows = cards.map((c) => {
    const title = (c.title || "").slice(0, 42).padEnd(42)
    const company = (c.company || "—").slice(0, 26).padEnd(26)
    const loc = (c.location || "—").slice(0, 24).padEnd(24)
    const date = c.date || "—"
    return `${c.id.padEnd(11)} ${title} ${company} ${loc} ${date}`
  })
  const header =
    "ID".padEnd(11) +
    " " +
    "TITLE".padEnd(42) +
    " " +
    "COMPANY".padEnd(26) +
    " " +
    "LOCATION".padEnd(24) +
    " DATE"
  return [header, "-".repeat(header.length), ...rows].join("\n")
}

export async function runSearch(opts: SearchOpts): Promise<number> {
  try {
    const startPage = opts.page && opts.page > 0 ? opts.page : 1
    const targetLimit = opts.limit !== undefined && opts.limit >= 0 ? opts.limit : 10
    const maxPages = 5 // Safety cap: max 5 pages (up to 50 results) per CLI execution

    if (opts.limit === 0) {
      // Fast path for --limit 0: perform minimal single fetch or emit empty
      const html = await htmlFetch(buildUrl(opts, startPage))
      stripInvisible(parseJobCards(html))
      process.stdout.write(
        opts.format === "table"
          ? "No results.\n"
          : opts.format === "plain"
          ? "\n"
          : JSON.stringify({ meta: { count: 0, page: startPage }, results: [] }, null, 2) + "\n"
      )
      return 0
    }

    const allCards: JobCard[] = []
    const seenIds = new Set<string>()
    let currentPage = startPage

    while (allCards.length < targetLimit && (currentPage - startPage) < maxPages) {
      const url = buildUrl(opts, currentPage)
      let html = ""
      try {
        html = await htmlFetch(url)
      } catch (err) {
        // If we already obtained results on prior pages, output what we have instead of failing
        if (allCards.length > 0) {
          break
        }
        throw err
      }

      const pageCards = stripInvisible(parseJobCards(html))
      if (pageCards.length === 0) {
        break
      }

      let newCardsOnPage = 0
      for (const card of pageCards) {
        if (!seenIds.has(card.id)) {
          seenIds.add(card.id)
          allCards.push(card)
          newCardsOnPage++
          if (allCards.length >= targetLimit) {
            break
          }
        }
      }

      // If page returned no new cards or fewer than 10 cards, no more results exist
      if (newCardsOnPage === 0 || pageCards.length < 10) {
        break
      }

      currentPage++

      // Politeness sleep between page requests to avoid triggering LinkedIn burst rate-limiting
      if (allCards.length < targetLimit) {
        await new Promise((r) => setTimeout(r, 1000 + Math.floor(Math.random() * 500)))
      }
    }

    let cards = allCards
    if (opts.limit !== undefined && opts.limit >= 0) {
      cards = cards.slice(0, opts.limit)
    }

    if (opts.format === "table") {
      process.stdout.write(renderTable(cards) + "\n")
    } else if (opts.format === "plain") {
      process.stdout.write(
        cards
          .map(
            (c) =>
              `${c.title}\n  ${c.company || "—"} · ${c.location || "—"} · ${c.date || "—"}\n  id: ${c.id}\n  ${c.url}`,
          )
          .join("\n\n") + "\n",
      )
    } else {
      process.stdout.write(
        JSON.stringify(
          { meta: { count: cards.length, page: startPage }, results: cards },
          null,
          2,
        ) + "\n",
      )
    }
    return 0
  } catch (e) {
    writeError(e instanceof Error ? e.message : String(e), "SEARCH_FAILED")
    return 1
  }
}
