import { matchFile, type LinkVerdict } from "../contextual/mediaModel";
import type { MediaFacts } from "../media/inspect";
import { sourceHasAudio, sourceHasVideo, type MediaSource, type SourceLookup } from "../media/source";
import { isGenerated, type TimelineDocument, type TimelineMedia } from "../timeline/model";

/** Timeline media whose file is not open in this session. Titles live in the document and are never offline. */
export function offlineMedia(document: TimelineDocument, sources: SourceLookup): TimelineMedia[] {
  return document.media.filter((media) => !isGenerated(media) && !sources.media(media.id));
}
/** Decides whether an opened file may stand in for offline timeline media. The contextual player's fingerprint rule decides;
 *  a file that passes it must also be playable and of the same kind, so a clip never points at media its track cannot carry. */
export function relinkVerdict(media: TimelineMedia, facts: MediaFacts, source: MediaSource | null): LinkVerdict {
  const verdict = matchFile(media, facts);
  if (!verdict.ok) return verdict;
  if (!source) return { ok: false, reason: facts.warning ?? `${facts.name} cannot be played in this browser.` };
  if (sourceHasVideo(source) !== media.has_video || sourceHasAudio(source) !== media.has_audio) {
    return { ok: false, reason: `${facts.name} is a different kind of media from ${media.name}; choose the original file.` };
  }
  return verdict;
}
