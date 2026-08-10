import { useState } from "react";
import { parseSSEBuffer } from "./sse.js";

export default function App() {
  const [sessionId, setSessionId] = useState(null);
  const [messages, setMessages] = useState([]);
  const [trace, setTrace] = useState([]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);

  async function sendMessage() {
    if (!input.trim() || busy) return;
    const userText = input;
    setMessages((prev) => [...prev, { role: "user", text: userText }]);
    setInput("");
    setBusy(true);

    try {
      const response = await fetch("/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ session_id: sessionId, message: userText }),
      });
      if (!response.ok || !response.body) {
        throw new Error(`Request failed: ${response.status}`);
      }
      const reader = response.body.getReader();
      const decoder = new TextDecoder();
      let buffer = "";

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        const { frames, remainder } = parseSSEBuffer(buffer);
        buffer = remainder;
        for (const frame of frames) {
          if (frame.data.session_id && !sessionId) setSessionId(frame.data.session_id);
          if (frame.event === "tool_call" || frame.event === "tool_result") {
            setTrace((prev) => [...prev, frame]);
          } else if (frame.event === "final") {
            setMessages((prev) => [...prev, { role: "assistant", text: frame.data.text }]);
          } else if (frame.event === "refused" || frame.event === "budget_exceeded") {
            setMessages((prev) => [...prev, { role: "assistant", text: frame.data.message }]);
          }
        }
      }
    } catch (err) {
      setMessages((prev) => [...prev, { role: "assistant", text: `Something went wrong: ${err.message}` }]);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="layout">
      <div className="chat-pane">
        <h1>Campaign Copilot</h1>
        <div className="messages">
          {messages.map((m, i) => (
            <div key={i} className={`message ${m.role}`}>
              <strong>{m.role === "user" ? "You" : "Copilot"}:</strong> {m.text}
            </div>
          ))}
        </div>
        <div className="composer">
          <input
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && sendMessage()}
            placeholder="Plan a 4-week campaign in Zone X, budget £50k, audience commuters."
            disabled={busy}
          />
          <button onClick={sendMessage} disabled={busy}>Send</button>
        </div>
      </div>
      <div className="trace-pane">
        <h2>Agent Trace</h2>
        {trace.map((frame, i) => (
          <div key={i} className={`trace-event ${frame.event}`}>
            <div className="trace-header">
              {frame.event}: {frame.data.name}
            </div>
            <pre>
              {JSON.stringify(
                frame.event === "tool_call" ? frame.data.arguments : frame.data.result,
                null,
                2
              )}
            </pre>
          </div>
        ))}
      </div>
    </div>
  );
}
