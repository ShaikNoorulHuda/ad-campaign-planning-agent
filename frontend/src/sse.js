/**
 * Parses a buffered SSE stream into complete frames plus any leftover
 * partial frame, so the caller keeps feeding it more chunks as they arrive.
 * A frame looks like "event: tool_call\ndata: {...}\n\n".
 */
export function parseSSEBuffer(buffer) {
  const frames = [];
  const parts = buffer.split("\n\n");
  const remainder = parts.pop(); // last part may be incomplete — held back
  for (const part of parts) {
    if (!part.trim()) continue;
    const eventLine = part.split("\n").find((l) => l.startsWith("event:"));
    const dataLine = part.split("\n").find((l) => l.startsWith("data:"));
    if (!eventLine || !dataLine) continue;
    frames.push({
      event: eventLine.slice("event:".length).trim(),
      data: JSON.parse(dataLine.slice("data:".length).trim()),
    });
  }
  return { frames, remainder };
}
