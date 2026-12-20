import { zipSync, type Zippable } from "fflate";
import { FULL, adapt, loadSource } from "./image";
import type { Limits } from "./rules";

/** A file and where it sits inside the chosen folder, with "/" between folders. */
export type Entry = { file: File; path: string };

export type Outcome =
  | { path: string; status: "done"; output: string; width: number; height: number; bytes: number; untouched: boolean }
  | { path: string; status: "too-big"; output: string; width: number; height: number; bytes: number }
  | { path: string; status: "failed" }
  | { path: string; status: "skipped" };

const IMAGE = /\.(jpe?g|jfif|png|webp|heic|heif|avif|gif|bmp|tiff?)$/i;

/** System clutter that is never part of what the person meant to send. */
const isJunk = (path: string) =>
  path.split("/").some((part) => part.startsWith(".") || part === "__MACOSX" || part === "Thumbs.db");

export const isImage = (entry: Entry) => IMAGE.test(entry.path) || entry.file.type.startsWith("image/");

export function fromInput(files: FileList | File[]): Entry[] {
  return Array.from(files, (file) => ({ file, path: file.webkitRelativePath || file.name }))
    .filter((e) => !isJunk(e.path))
    .sort((a, b) => a.path.localeCompare(b.path));
}

/** Walks folders dropped onto the page. Browsers hand them over as entries, not files. */
export async function fromDrop(items: DataTransferItemList): Promise<Entry[]> {
  const roots = Array.from(items, (item) => item.webkitGetAsEntry?.()).filter(
    (e): e is FileSystemEntry => !!e,
  );
  const out: Entry[] = [];

  const walk = async (entry: FileSystemEntry, prefix: string): Promise<void> => {
    const path = prefix + entry.name;
    if (entry.isFile) {
      const file = await new Promise<File>((resolve, reject) =>
        (entry as FileSystemFileEntry).file(resolve, reject),
      );
      out.push({ file, path });
      return;
    }
    const reader = (entry as FileSystemDirectoryEntry).createReader();
    // readEntries returns at most 100 entries per call, so keep reading until it is empty.
    for (;;) {
      const batch = await new Promise<FileSystemEntry[]>((resolve, reject) =>
        reader.readEntries(resolve, reject),
      );
      if (!batch.length) break;
      for (const child of batch) await walk(child, `${path}/`);
    }
  };

  for (const root of roots) await walk(root, "");
  return out.filter((e) => !isJunk(e.path)).sort((a, b) => a.path.localeCompare(b.path));
}

/** Name of the folder that holds everything, when there is exactly one. */
export function rootName(entries: Entry[]) {
  const first = entries[0]?.path.split("/");
  if (!first || first.length < 2) return null;
  return entries.every((e) => e.path.startsWith(`${first[0]}/`)) ? first[0] : null;
}

function withExtension(path: string, extension: string) {
  const slash = path.lastIndexOf("/");
  const dot = path.lastIndexOf(".");
  const base = dot > slash ? path.slice(0, dot) : path;
  return `${base}.${extension}`;
}

/** photo.jpg, photo (2).jpg, … when two sources end up with the same name. */
function unique(path: string, taken: Set<string>) {
  let candidate = path;
  for (let n = 2; taken.has(candidate.toLowerCase()); n++) {
    const dot = path.lastIndexOf(".");
    candidate = `${path.slice(0, dot)} (${n})${path.slice(dot)}`;
  }
  taken.add(candidate.toLowerCase());
  return candidate;
}

export async function processAll(
  entries: Entry[],
  limits: Limits,
  {
    signal,
    onProgress,
  }: { signal: AbortSignal; onProgress: (done: number, total: number, current: string) => void },
) {
  const images = entries.filter(isImage);
  const files: Zippable = {};
  const taken = new Set<string>();
  const outcomes: Outcome[] = entries.filter((e) => !isImage(e)).map((e) => ({ path: e.path, status: "skipped" }));

  for (let i = 0; i < images.length; i++) {
    if (signal.aborted) throw new DOMException("cancelled", "AbortError");
    const { file, path } = images[i];
    onProgress(i, images.length, path);
    try {
      const source = await loadSource(file);
      const result = await adapt(source, FULL, limits);
      source.canvas.width = source.canvas.height = 0; // frees the pixels at once on mobile
      const output = unique(result.untouched ? path : withExtension(path, result.extension), taken);
      // JPG and PNG are already compressed: storing them as they are keeps zipping instant.
      files[output] = [new Uint8Array(await result.blob.arrayBuffer()), { level: 0 }];
      const facts = { path, output, width: result.width, height: result.height, bytes: result.blob.size };
      outcomes.push(
        result.fits ? { ...facts, status: "done", untouched: result.untouched } : { ...facts, status: "too-big" },
      );
    } catch {
      outcomes.push({ path, status: "failed" });
    }
  }
  onProgress(images.length, images.length, "");

  const zip = Object.keys(files).length ? new Blob([zipSync(files)], { type: "application/zip" }) : null;
  outcomes.sort((a, b) => a.path.localeCompare(b.path));
  return { zip, outcomes };
}
