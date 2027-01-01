/** Two element builders the research page's files share, so no text ever goes through innerHTML. */

type Kid = Node | string | null | false | undefined
type Attrs = Record<string, string | number | boolean | null | undefined>

/**
 * In: a new element, its attributes and its children. Out: the same element, filled.
 * `true` writes an empty attribute; null, undefined and false write none. Children that are strings become text.
 */
function fill<T extends Element>(el: T, attrs: Attrs, kids: Kid[]): T {
  for (const [name, value] of Object.entries(attrs)) {
    if (value === null || value === undefined || value === false) continue
    el.setAttribute(name, value === true ? '' : String(value))
  }
  for (const kid of kids) if (kid) el.append(kid)
  return el
}

/**
 * In: a tag name, attributes, children. Out: that HTML element.
 * Used for everything on the page that is words, controls or bars.
 */
export const h = <K extends keyof HTMLElementTagNameMap>(tag: K, attrs: Attrs = {}, ...kids: Kid[]): HTMLElementTagNameMap[K] =>
  fill(document.createElement(tag), attrs, kids)

/**
 * In: an SVG tag name, attributes, children. Out: that SVG element.
 * Used for chart plots, line samples and the status marks.
 */
export const s = <K extends keyof SVGElementTagNameMap>(tag: K, attrs: Attrs = {}, ...kids: Kid[]): SVGElementTagNameMap[K] =>
  fill(document.createElementNS('http://www.w3.org/2000/svg', tag), attrs, kids)
