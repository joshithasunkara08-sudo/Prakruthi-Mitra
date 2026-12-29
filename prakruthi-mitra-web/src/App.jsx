import { useEffect, useRef, useState } from "react";
import AuthScreen from "./AuthScreen";
import { authApi, getToken, setToken, voiceApi } from "./api";
import "./styles.css";

export default function App() {
  const [farmer, setFarmer] = useState(null);
  const [checkingSession, setCheckingSession] = useState(true);
  const [messages, setMessages] = useState([
    { role: "assistant", content: "Namaskaram! Tap Speak Now to ask about crops, weather, or reminders." },
  ]);
  const [recording, setRecording] = useState(false);
  const [status, setStatus] = useState("Ready for direct voice input");
  const [replyAudioUrl, setReplyAudioUrl] = useState("");
  const [alertAudioUrl, setAlertAudioUrl] = useState("");
  const [reminders, setReminders] = useState([]);

  const stopFnRef = useRef(null);
  const seenAlertsRef = useRef(new Set());

  useEffect(() => {
    if (!getToken()) {
      setCheckingSession(false);
      return;
    }
    authApi
      .me()
      .then((res) => setFarmer(res.farmer))
      .catch(() => setToken(""))
      .finally(() => setCheckingSession(false));
  }, []);

  useEffect(() => {
    if (!farmer) return;
    let active = true;
    const poll = async () => {
      try {
        const data = await voiceApi.reminders();
        if (!active) return;
        const list = data.reminders || [];
        setReminders(list);
        const triggered = list.filter(
          (r) => r.status === "TRIGGERED" && !seenAlertsRef.current.has(r.id) && (r.audio_url || r.audio_file)
        );
        if (triggered.length) {
          const latest = triggered[triggered.length - 1];
          triggered.forEach((r) => seenAlertsRef.current.add(r.id));
          setAlertAudioUrl(voiceApi.audioUrl(latest.audio_url || latest.audio_file));
        }
      } catch {
        // Ignore transient poll errors
      }
    };
    poll();
    const id = setInterval(poll, 3000);
    return () => {
      active = false;
      clearInterval(id);
    };
  }, [farmer]);

  const toggleMic = async () => {
    if (recording && stopFnRef.current) {
      stopFnRef.current();
      return;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const AudioCtx = window.AudioContext || window.webkitAudioContext;
      const ctx = new AudioCtx();
      const src = ctx.createMediaStreamSource(stream);
      const analyser = ctx.createAnalyser();
      analyser.fftSize = 2048;
      src.connect(analyser);

      const mimeType = MediaRecorder.isTypeSupported("audio/webm;codecs=opus") ? "audio/webm;codecs=opus" : "";
      const recorder = mimeType ? new MediaRecorder(stream, { mimeType }) : new MediaRecorder(stream);
      const chunks = [];
      recorder.ondataavailable = (e) => e.data?.size && chunks.push(e.data);

      let silenceStart = null;
      let speechDetected = false;
      let rafId = null;

      recorder.onstop = async () => {
        if (rafId) cancelAnimationFrame(rafId);
        stream.getTracks().forEach((t) => t.stop());
        ctx.close().catch(() => {});
        setRecording(false);

        const blob = new Blob(chunks, { type: recorder.mimeType || "audio/webm" });
        if (!blob.size) {
          setStatus("No audio captured — try again.");
          return;
        }
        setStatus("Processing voice with Prakruthi Mitra...");
        try {
          const data = await voiceApi.sendAudio(blob);
          setMessages((prev) => [
            ...prev,
            { role: "user", content: data.farmer_transcript || "(voice query)" },
            { role: "assistant", content: data.agent_response || "" },
          ]);
          if (data.audio_url || data.audio_file) {
            setReplyAudioUrl(voiceApi.audioUrl(data.audio_url || data.audio_file));
          }
          setStatus(`Ready (${data.language || farmer.preferred_lang})`);
        } catch (err) {
          setStatus(`Error: ${err.message}`);
        }
      };

      stopFnRef.current = () => recorder.state !== "inactive" && recorder.stop();

      const arr = new Uint8Array(analyser.frequencyBinCount);
      const monitor = () => {
        analyser.getByteTimeDomainData(arr);
        let sum = 0;
        for (let i = 0; i < arr.length; i++) {
          const v = (arr[i] - 128) / 128;
          sum += v * v;
        }
        const rms = Math.sqrt(sum / arr.length);
        if (rms > 0.02) {
          speechDetected = true;
          silenceStart = null;
        } else if (speechDetected) {
          silenceStart ??= performance.now();
          if (performance.now() - silenceStart > 1600) {
            stopFnRef.current?.();
            return;
          }
        }
        rafId = requestAnimationFrame(monitor);
      };

      recorder.start(250);
      setRecording(true);
      setStatus("Listening... auto-sends on pause");
      rafId = requestAnimationFrame(monitor);
    } catch (err) {
      setStatus(`Mic error: ${err.message}`);
    }
  };

  const logout = () => {
    setToken("");
    setFarmer(null);
  };

  if (checkingSession) return <div className="center-msg">Checking farmer session...</div>;
  if (!farmer) return <AuthScreen onAuthenticated={setFarmer} />;

  const pending = reminders.filter((r) => r.status === "SCHEDULED").length;
  const played = reminders.filter((r) => r.status === "TRIGGERED").length;

  return (
    <div className="page-wrap">
      <div className="shell">
        <header className="topbar">
          <div>
            <h2>🌱 Prakruthi Mitra</h2>
            <p>
              {farmer.full_name} {farmer.village ? `• ${farmer.village}` : ""} • {farmer.preferred_lang}
            </p>
          </div>
          <button className="ghost-btn" onClick={logout}>Logout</button>
        </header>

        <div className="thread">
          {messages.map((m, i) => (
            <div key={i} className={`bubble ${m.role}`}>
              {m.content}
            </div>
          ))}
        </div>

        <div className="mic-dock">
          <button className={`mic-btn ${recording ? "live" : ""}`} onClick={toggleMic}>
            {recording ? "⏹ Stop & Send" : "🎤 Speak Now"}
          </button>
          <span className="status-text">{status}</span>
          <button className="ghost-btn" onClick={() => setMessages([])}>Clear</button>
        </div>
      </div>

      <section className="tray">
        <div className="tray-meta">
          ⏰ Reminders: <strong>{pending}</strong> pending • <strong>{played}</strong> played
        </div>
        <div className="audio-grid">
          <div>
            <div className="audio-label">🔊 AI Reply</div>
            <audio controls autoPlay src={replyAudioUrl || undefined} />
          </div>
          <div>
            <div className="audio-label">⏰ Reminder Alert</div>
            <audio controls autoPlay src={alertAudioUrl || undefined} />
          </div>
        </div>
      </section>
    </div>
  );
}