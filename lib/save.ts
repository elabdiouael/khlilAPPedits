/**
 * Saving the finished photo on a phone.
 *
 * A web page cannot write into the photo library by itself. On iPhone and iPad a plain
 * download lands in the Files app, so we hand the image to the share sheet instead,
 * whose "Save Image" puts it straight into Photos. On Android a download already lands
 * in the Download album of the gallery, so a plain download is the direct route there.
 */

export type Platform = "ios" | "android" | "other";

export function detectPlatform(): Platform {
  if (typeof navigator === "undefined") return "other";
  const ua = navigator.userAgent;
  // iPadOS reports itself as a Mac; touch support gives it away.
  if (/iPhone|iPad|iPod/.test(ua) || (/Macintosh/.test(ua) && navigator.maxTouchPoints > 1)) return "ios";
  if (/Android/i.test(ua)) return "android";
  return "other";
}

/** The photo as a file the share sheet accepts, or null where sharing files is not offered. */
export function shareableFile(blob: Blob, name: string): File | null {
  if (typeof navigator.canShare !== "function" || typeof navigator.share !== "function") return null;
  const file = new File([blob], name, { type: blob.type || "image/jpeg", lastModified: Date.now() });
  try {
    return navigator.canShare({ files: [file] }) ? file : null;
  } catch {
    return null;
  }
}

export type SaveOutcome = "shared" | "cancelled" | "failed";

/** Opens the share sheet with the photo. Must run inside the tap that asked for it. */
export async function shareImage(file: File): Promise<SaveOutcome> {
  try {
    await navigator.share({ files: [file] });
    return "shared";
  } catch (error) {
    return error instanceof DOMException && error.name === "AbortError" ? "cancelled" : "failed";
  }
}
