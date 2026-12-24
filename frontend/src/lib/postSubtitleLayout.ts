// Same bottom anchor as PostSubtitles.bottom_margin in the MP4 renderer.
export function subtitleMargin(height: number, top: number, bottom: number, position: number) {
  const travel = Math.max(0, bottom - top - 86 - 182)
  return height - bottom + 86 + Math.round(travel * position / 100)
}

// Match the 38-character soft limit and sentence preference of _ass_escape.
export function subtitleLines(text: string) {
  const clean = text.replace(/>{2,}/g, " ").trim().replace(/\s+/g, " ")
  if (clean.length <= 38) return clean
  const spaces = Array.from(clean.matchAll(/ /g), match => match.index)
  const candidates = spaces.filter(i => Math.max(i, clean.length - i - 1) <= 38)
  const score = (i: number) => (".!?".includes(clean[i - 1]) ? 0 : clean.length) + Math.abs(2 * i - clean.length)
  const cut = candidates.sort((a, b) => score(a) - score(b))[0] ?? spaces.filter(i => i <= 38).at(-1) ?? spaces[0]
  return cut == null ? clean : clean.slice(0, cut) + "\n" + clean.slice(cut + 1)
}
