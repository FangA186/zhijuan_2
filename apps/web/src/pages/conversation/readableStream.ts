/** Pull readable human text out of an unfinished JSON stream (no raw JSON shown). */
export function readableTextFromStream(raw?: string): string[] {
  if (!raw) return [];
  const values: string[] = [];
  const pattern = /"(?:text|title|delta|reason|message)"\s*:\s*"((?:[^"\\]|\\.)*)"/g;
  let match: RegExpExecArray | null;
  while ((match = pattern.exec(raw)) !== null) {
    try {
      const value = JSON.parse(`"${match[1]}"`) as string;
      if (value.trim()) values.push(value);
    } catch { /* keep scanning an incomplete escape */ }
  }
  return values;
}
