import { describe, expect, it } from "vitest";
import { parseSSEBuffer } from "./sse.js";

describe("parseSSEBuffer", () => {
  it("parses a single complete frame", () => {
    const buffer = 'event: tool_call\ndata: {"name":"check_inventory"}\n\n';
    const { frames, remainder } = parseSSEBuffer(buffer);
    expect(frames).toHaveLength(1);
    expect(frames[0].event).toBe("tool_call");
    expect(frames[0].data.name).toBe("check_inventory");
    expect(remainder).toBe("");
  });

  it("holds back an incomplete trailing frame", () => {
    const buffer = 'event: final\ndata: {"text":"done"}\n\nevent: tool_';
    const { frames, remainder } = parseSSEBuffer(buffer);
    expect(frames).toHaveLength(1);
    expect(remainder).toBe("event: tool_");
  });

  it("parses multiple complete frames in one buffer", () => {
    const buffer =
      'event: tool_call\ndata: {"name":"a"}\n\nevent: tool_result\ndata: {"name":"a","result":{}}\n\n';
    const { frames } = parseSSEBuffer(buffer);
    expect(frames.map((f) => f.event)).toEqual(["tool_call", "tool_result"]);
  });
});
