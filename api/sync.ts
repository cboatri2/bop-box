import { cleanDoc, cleanFamily, emptyDoc, emptyFamily, mergeDocs, mergeFamily, type FamilyDoc, type SyncDoc } from '../src/lib/syncDoc.js'
import { bearer, familyOf, hash, json, preflight, readDoc, spotifyUserOf, writeDoc } from './_shared.js'

// Family settings sync for Bop Box.
//
// The caller proves who they are with their Spotify access token: we ask Spotify "who is this?"
// and only ever read or write that account's own document, plus the family's copy of the kids'
// settings when the account is linked to a family (see grownup.ts and syncDoc.ts). Nothing else is
// stored: no tokens, no emails, just kids' Bop Box settings. Documents live in a private Vercel Blob store.

const MAX_BYTES = 64 * 1024
const pathFor = (userId: string) => `accounts/${hash(`bopbox:${userId}`)}.json`
const familyPathFor = (grownupId: string) => `families/${hash(`bopbox:${grownupId}`)}.json`

async function read(path: string) {
  const found = await readDoc<unknown>(path)
  return found ? { doc: cleanDoc(found.data) ?? emptyDoc(), etag: found.etag } : null
}

async function readFamily(path: string) {
  const found = await readDoc<unknown>(path)
  return found ? { doc: cleanFamily(found.data) ?? emptyFamily(), etag: found.etag } : null
}

/** Read, merge, write only if nobody else wrote in between; otherwise try again. Null if it stayed busy. */
async function mergeInto<D>(
  path: string,
  incoming: D,
  readFn: (p: string) => Promise<{ doc: D; etag: string } | null>,
  empty: () => D,
  merge: (a: D, b: D) => D,
): Promise<D | null> {
  for (let attempt = 0; attempt < 4; attempt++) {
    const current = await readFn(path)
    const merged = merge(current?.doc ?? empty(), incoming)
    if (await writeDoc(path, merged, current?.etag ?? null)) return merged
  }
  return null
}

export const OPTIONS = preflight

/** The account's document, plus `family` (the family's copy) when the account is in a family. */
export async function GET(req: Request) {
  const user = await spotifyUserOf(bearer(req))
  if (!user) return json(req, { error: 'not signed in' }, 401)
  const [found, gid] = await Promise.all([read(pathFor(user.id)), familyOf(user.id)])
  const family = gid ? (await readFamily(familyPathFor(gid)))?.doc ?? emptyFamily() : undefined
  return json(req, { ...(found?.doc ?? emptyDoc()), ...(family ? { family } : {}) })
}

/** Body: a SyncDoc for the account, optionally with `family` (a FamilyDoc). Returns both merged. */
export async function PUT(req: Request) {
  const user = await spotifyUserOf(bearer(req))
  if (!user) return json(req, { error: 'not signed in' }, 401)
  const text = await req.text()
  if (text.length > MAX_BYTES) return json(req, { error: 'too big' }, 413)
  let raw: unknown
  try {
    raw = JSON.parse(text)
  } catch {
    return json(req, { error: 'bad document' }, 400)
  }
  const incoming = cleanDoc(raw)
  if (!incoming) return json(req, { error: 'bad document' }, 400)
  const incomingFamily = cleanFamily((raw as { family?: unknown }).family)

  // A device that can't sign in as this kid sends only the family part: leave the account's document alone.
  const accountPart = Object.keys(incoming.kids).length || incoming.pin || incoming.deletedMixes?.length
  const gid = incomingFamily ? await familyOf(user.id) : null

  const [account, family] = await Promise.all([
    accountPart
      ? mergeInto<SyncDoc>(pathFor(user.id), incoming, read, emptyDoc, mergeDocs)
      : read(pathFor(user.id)).then((f) => f?.doc ?? emptyDoc()),
    gid && incomingFamily
      ? mergeInto<FamilyDoc>(familyPathFor(gid), incomingFamily, readFamily, emptyFamily, mergeFamily)
      : Promise.resolve(undefined),
  ])
  if (!account || family === null) return json(req, { error: 'busy, try again' }, 409)
  return json(req, { ...account, ...(family ? { family } : {}) })
}
