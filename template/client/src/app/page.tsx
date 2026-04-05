"use client";

import { useState, useEffect, useRef, useCallback } from "react";

/* ═══════════════════════════════════════════════════════════════════════════════
   TYPES
   ═══════════════════════════════════════════════════════════════════════════════ */

interface Message {
  id: string;
  role: "user" | "assistant";
  content: string;
  intent?: string;
  entities?: Record<string, any>;
  apiData?: any;
  timestamp: number;
}

interface LatencyData {
  stt_ms?: number;
  classifiers_ms?: number;
  entity_extraction_ms?: number;
  api_call_ms?: number;
  llm_first_token_ms?: number;
  total?: number;
}

/* ═══════════════════════════════════════════════════════════════════════════════
   INTENT CONFIG
   ═══════════════════════════════════════════════════════════════════════════════ */

const INTENT_ICONS: Record<string, string> = {
  pnr_status: "🎫",
  seat_availability: "💺",
  train_search: "🔍",
  booking: "📋",
  fare_inquiry: "💰",
  train_schedule: "🕐",
  train_status: "📌",
  general: "ℹ️",
  greeting: "👋",
};

const INTENT_LABELS: Record<string, string> = {
  pnr_status: "PNR Status",
  seat_availability: "Seat Availability",
  train_search: "Train Search",
  booking: "Booking",
  fare_inquiry: "Fare Inquiry",
  train_schedule: "Train Schedule",
  train_status: "Live Train Status",
  general: "General Info",
  greeting: "Greeting",
};

/* ═══════════════════════════════════════════════════════════════════════════════
   HELPER COMPONENTS
   ═══════════════════════════════════════════════════════════════════════════════ */

function TrainCard({ train, searchDate }: { train: any; searchDate?: string }) {
  const typeClass = (train.train_type || "superfast").toLowerCase();

  let arrivalDateStr = "";
  if (searchDate && train.duration && train.departure) {
    try {
      const depDate = new Date(searchDate);
      if (!isNaN(depDate.getTime())) {
        const [hrs, mins] = train.departure.split('.').map(Number);
        depDate.setHours(hrs || 0, mins || 0);
        const durMatch = train.duration.match(/(\d+)h\s*(\d+)m/);
        if (durMatch) {
          const arrDate = new Date(depDate.getTime() + (parseInt(durMatch[1]) * 60 + parseInt(durMatch[2])) * 60000);
          const months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
          arrivalDateStr = `${String(arrDate.getDate()).padStart(2, '0')}-${months[arrDate.getMonth()]}-${arrDate.getFullYear()}`;
        }
      }
    } catch (e) {
      // Ignored
    }
  }

  let bookUrl = "https://www.railyatri.in/booking/trains-between-stations";
  if (train.from_code && train.to_code && searchDate) {
    try {
      let dd, mm, yyyy;
      if (/^\d{4}-\d{2}-\d{2}$/.test(searchDate)) {
        [yyyy, mm, dd] = searchDate.split("-");
      } else {
        const d = new Date(searchDate);
        if (!isNaN(d.getTime())) {
          dd = String(d.getDate()).padStart(2, '0');
          mm = String(d.getMonth() + 1).padStart(2, '0');
          yyyy = d.getFullYear();
        }
      }
      
      if (dd && mm && yyyy) {
        // RailYatri cleanly maps station codes (e.g., NZM to BSR) without rejecting secondary stations
        bookUrl = `https://www.railyatri.in/booking/trains-between-stations?from_code=${train.from_code}&to_code=${train.to_code}&journey_date=${dd}-${mm}-${yyyy}`;
      }
    } catch (e) {}
  }

  return (
    <div className="train-card">
      <div className="train-card-header">
        <div>
          <span className="train-card-name">{train.train_name}</span>
          <span className="train-card-number" style={{ marginLeft: 8 }}>
            #{train.train_number}
          </span>
        </div>
        <span className={`train-card-type ${typeClass}`}>
          {train.train_type}
        </span>
      </div>
      <div className="train-card-route">
        <div className="train-card-station">
          <div className="train-card-station-code">{train.from_code}</div>
          <div className="train-card-station-time">{train.departure}</div>
          {searchDate && <div style={{ fontSize: 11, color: "var(--text-muted)", marginTop: 4 }}>{searchDate}</div>}
        </div>
        <div className="train-card-route-line">
          <span className="train-card-duration">{train.duration}</span>
        </div>
        <div className="train-card-station">
          <div className="train-card-station-code">{train.to_code}</div>
          <div className="train-card-station-time">{train.arrival}</div>
          {arrivalDateStr && <div style={{ fontSize: 11, color: "var(--text-muted)", marginTop: 4, textAlign: 'right' }}>{arrivalDateStr}</div>}
        </div>
      </div>
      {train.availability && (
        <div className="train-card-avail">
          {Object.entries(train.availability).map(([cls, status]: [string, any]) => {
            const s = typeof status === "string" ? status : "";
            const isAvail = s.startsWith("AVAILABLE");
            const isRac = s.startsWith("RAC");
            const fare = train.fares && train.fares[cls] ? train.fares[cls] : null;
            return (
              <span
                key={cls}
                className={`avail-badge ${isAvail ? "available" : isRac ? "rac" : "waitlist"}`}
              >
                {cls}: {s} {fare ? ` | ₹${fare}` : ""}
              </span>
            );
          })}
        </div>
      )}
      
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginTop: 12 }}>
        {train.runs_on ? (
          <div style={{ fontSize: 11, color: "var(--text-muted)" }}>
            Runs: {train.runs_on}
          </div>
        ) : <div />}
        
        <a 
          href={bookUrl}
          target="_blank"
          rel="noopener noreferrer"
          style={{
            fontSize: '11px',
            background: 'var(--brand-primary)',
            color: '#fff',
            padding: '4px 12px',
            borderRadius: '4px',
            textDecoration: 'none',
            fontWeight: 600,
            textTransform: 'uppercase',
            letterSpacing: '0.5px',
            transition: 'opacity 0.2s'
          }}
          onMouseOver={(e) => (e.currentTarget.style.opacity = '0.8')}
          onMouseOut={(e) => (e.currentTarget.style.opacity = '1')}
        >
          Book Ticket
        </a>
      </div>
    </div>
  );
}

function PnrCard({ data }: { data: any }) {
  const overallStatus = data.overall_status || data.current_status || "CNF";
  const statusClass =
    overallStatus === "CONFIRMED" || overallStatus === "CNF" ? "confirmed"
    : overallStatus === "RAC" ? "rac"
    : overallStatus === "CANCELLED" ? "cancelled"
    : "waitlist";
  const statusLabel =
    overallStatus === "CONFIRMED" || overallStatus === "CNF" ? "CONFIRMED"
    : overallStatus === "RAC" ? "RAC"
    : overallStatus === "CANCELLED" ? "CANCELLED"
    : `WAITLIST`;

  return (
    <div className="pnr-card">
      {/* Header */}
      <div className="pnr-card-header">
        <span className="pnr-card-number">PNR: {data.pnr}</span>
        <span className={`pnr-status-badge ${statusClass}`}>{statusLabel}</span>
      </div>

      {/* Train Info */}
      <div className="pnr-train-info">
        <div className="pnr-train-name">
          {data.train_name} ({data.train_number})
        </div>
      </div>

      {/* Route with times */}
      <div className="pnr-route-section">
        <div className="pnr-route-station">
          <span className="pnr-station-name">{data.boarding_point || data.from_station || data.from_code}</span>
          <span className="pnr-station-code">{data.boarding_code || data.from_code}</span>
          {data.departure_time && <span className="pnr-station-time">{data.departure_time}</span>}
        </div>
        <div className="pnr-route-arrow">→</div>
        <div className="pnr-route-station">
          <span className="pnr-station-name">{data.reservation_upto || data.to_station || data.to_code}</span>
          <span className="pnr-station-code">{data.reservation_upto_code || data.to_code}</span>
          {data.arrival_time && <span className="pnr-station-time">{data.arrival_time}</span>}
        </div>
      </div>

      {/* Journey Details Grid */}
      <div className="pnr-card-details">
        <div className="pnr-detail">
          <span className="pnr-detail-label">Date</span>
          <span className="pnr-detail-value">{data.date_of_journey}</span>
        </div>
        <div className="pnr-detail">
          <span className="pnr-detail-label">Class</span>
          <span className="pnr-detail-value">{data.travel_class}</span>
        </div>
        <div className="pnr-detail">
          <span className="pnr-detail-label">Quota</span>
          <span className="pnr-detail-value">{data.quota || "GN"}</span>
        </div>
        {data.expected_platform && (
          <div className="pnr-detail">
            <span className="pnr-detail-label">Platform</span>
            <span className="pnr-detail-value">{data.expected_platform}</span>
          </div>
        )}
        <div className="pnr-detail">
          <span className="pnr-detail-label">Chart</span>
          <span className="pnr-detail-value">{data.chart_status}</span>
        </div>
        {data.booking_fare && (
          <div className="pnr-detail">
            <span className="pnr-detail-label">Fare</span>
            <span className="pnr-detail-value">₹{data.booking_fare}</span>
          </div>
        )}
      </div>

      {/* Passenger Status Table */}
      {data.passengers && data.passengers.length > 0 && (
        <div className="pnr-passengers">
          <div className="pnr-passengers-header">Passenger Status</div>
          <table className="pnr-passengers-table">
            <thead>
              <tr>
                <th>S.No</th>
                <th>Current Status</th>
                <th>Booking Status</th>
                <th>Coach</th>
              </tr>
            </thead>
            <tbody>
              {data.passengers.map((p: any, i: number) => {
                const isCnf = (p.current_status || "").toUpperCase().includes("CNF");
                const isRac = (p.current_status || "").toUpperCase().includes("RAC");
                return (
                  <tr key={i}>
                    <td>{p.number}</td>
                    <td className={isCnf ? "pnr-status-cnf" : isRac ? "pnr-status-rac" : "pnr-status-wl"}>
                      {p.current_status}
                    </td>
                    <td>{p.booking_status}</td>
                    <td>{p.coach || p.booking_coach || "—"}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

function LiveStatusCard({ data }: { data: any }) {
  const isDelayed = data.status && data.status.toLowerCase().includes("delay");

  return (
    <div className="pnr-card">
      <div className="pnr-card-header">
        <span className="pnr-card-number">Train {data.train_number}</span>
        <span className={`pnr-status-badge ${isDelayed ? "waitlist" : "confirmed"}`}>
          {data.status || "Live Status"}
        </span>
      </div>

      <div className="pnr-train-info">
        <div className="pnr-train-name">
          {data.train_name}
        </div>
      </div>

      <div className="pnr-route-section">
        <div className="pnr-route-station">
          <span className="pnr-station-name">{data.current_station}</span>
          <span className="pnr-station-code">{data.current_station_code}</span>
          {data.departure_time && <span className="pnr-station-time">Departed: {data.departure_time}</span>}
        </div>
        <div className="pnr-route-arrow">→</div>
        <div className="pnr-route-station">
          <span className="pnr-station-name">{data.heading_towards}</span>
          <span className="pnr-station-code">{data.heading_towards_code}</span>
          <span className="pnr-station-time" style={{color: 'var(--text-muted)'}}>Arriving Next</span>
        </div>
      </div>

      <div className="pnr-card-details">
        <div className="pnr-detail">
          <span className="pnr-detail-label">Origin</span>
          <span className="pnr-detail-value">{data.origin}</span>
        </div>
        <div className="pnr-detail">
          <span className="pnr-detail-label">Destination</span>
          <span className="pnr-detail-value">{data.destination}</span>
        </div>
      </div>
    </div>
  );
}

function EntityTags({ entities }: { entities: Record<string, any> }) {
  const filtered = Object.entries(entities).filter(
    ([, v]) => v !== null && v !== undefined && v !== ""
  );
  if (filtered.length === 0) return null;
  return (
    <div className="entity-tags">
      {filtered.map(([key, val]) => (
        <span key={key} className="entity-tag">
          <span className="entity-tag-key">{key}:</span>
          {String(val)}
        </span>
      ))}
    </div>
  );
}

/* ═══════════════════════════════════════════════════════════════════════════════
   MAIN COMPONENT
   ═══════════════════════════════════════════════════════════════════════════════ */

export default function Home() {
  const [messages, setMessages] = useState<Message[]>([]);
  const [isConnected, setIsConnected] = useState(false);
  const [isRecording, setIsRecording] = useState(false);
  const [isAgentSpeaking, setIsAgentSpeaking] = useState(false);
  const [isAgentThinking, setIsAgentThinking] = useState(false);
  const [currentTranscript, setCurrentTranscript] = useState("");
  const [currentIntent, setCurrentIntent] = useState("greeting");
  const [latency, setLatency] = useState<LatencyData>({});
  const [inputMode, setInputMode] = useState<"voice" | "text">("voice");
  const [textInput, setTextInput] = useState("");
  const [streamingText, setStreamingText] = useState("");
  const [lastApiData, setLastApiData] = useState<any>(null);
  const [lastEntities, setLastEntities] = useState<Record<string, any>>({});

  const wsRef = useRef<WebSocket | null>(null);
  const transcriptRef = useRef("");
  const recognitionRef = useRef<any>(null);
  const chatEndRef = useRef<HTMLDivElement>(null);
  const sttStartRef = useRef<number>(0);
  const intentRef = useRef("greeting");
  const entitiesRef = useRef<Record<string, any>>({});
  const apiDataRef = useRef<any>(null);
  const hasStreamedRef = useRef(false);

  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, streamingText]);

  /* ─── WebSocket ─────────────────────────────────────────────────────── */

  useEffect(() => {
    connectWebSocket();
    return () => { wsRef.current?.close(); };
  }, []);

  const connectWebSocket = useCallback(() => {
    const ws = new WebSocket("ws://localhost:7860/ws");
    ws.onopen = () => {
      setIsConnected(true);
      console.log("🟢 Connected to RailVoice server");
    };
    ws.onclose = () => {
      setIsConnected(false);
      console.log("🔴 Disconnected");
      setTimeout(connectWebSocket, 3000);
    };
    ws.onerror = (err) => console.error("WS error:", err);
    ws.onmessage = (event) => handleServerMessage(JSON.parse(event.data));
    wsRef.current = ws;
  }, []);

  const handleServerMessage = useCallback((data: any) => {
    switch (data.type) {
      case "session_start":
        addMessage("assistant", data.greeting);
        speakText(data.greeting);
        break;

      case "classification":
        setCurrentIntent(data.intent);
        intentRef.current = data.intent;
        if (data.latency) setLatency((p) => ({ ...p, ...data.latency }));
        break;

      case "entities":
        setLastEntities(data.entities || {});
        entitiesRef.current = data.entities || {};
        if (data.latency) setLatency((p) => ({ ...p, ...data.latency }));
        break;

      case "api_result":
        setLastApiData(data.data);
        apiDataRef.current = data.data;
        if (data.latency) setLatency((p) => ({ ...p, ...data.latency }));
        break;

      case "token":
        setIsAgentThinking(false);
        if (!data.done) {
          hasStreamedRef.current = true;
          setStreamingText((prev) => prev + data.text);
        } else {
          setStreamingText((current) => {
            if (current) {
              addMessage("assistant", current, intentRef.current, entitiesRef.current, apiDataRef.current);
              speakText(current);
            }
            return "";
          });
        }
        break;

      case "response":
        // Only add if we didn't already stream this response
        if (!hasStreamedRef.current) {
          setIsAgentThinking(false);
          setStreamingText("");
          addMessage("assistant", data.text, data.intent);
          speakText(data.text);
        }
        break;

      case "latency_final":
        setLatency(data.latency);
        break;

      case "error":
        console.error("Server error:", data.message);
        break;
    }
  }, [currentIntent, lastEntities, lastApiData]);

  /* ─── Messaging ─────────────────────────────────────────────────────── */

  const addMessage = useCallback(
    (role: "user" | "assistant", content: string, intent?: string,
     entities?: Record<string, any>, apiData?: any) => {
      setMessages((prev) => {
        // Deduplicate: skip if last message from same role has identical content
        if (prev.length > 0) {
          const last = prev[prev.length - 1];
          if (last.role === role && last.content === content) return prev;
        }
        return [
          ...prev,
          {
            id: Date.now().toString() + Math.random().toString(36).slice(2),
            role, content, intent, entities, apiData, timestamp: Date.now(),
          },
        ];
      });
    }, []
  );

  const sendMessage = useCallback(
    (text: string, sttMs = 0) => {
      if (!text.trim() || !wsRef.current) return;
      addMessage("user", text);
      setIsAgentThinking(true);
      setStreamingText("");
      hasStreamedRef.current = false;
      setLastApiData(null);
      setLastEntities({});
      setLatency({ stt_ms: sttMs });
      wsRef.current.send(JSON.stringify({ type: "message", text, stt_latency: sttMs }));
    }, [addMessage]
  );
  
  const handleTextSend = useCallback(() => {
    if (!textInput.trim()) return;
    sendMessage(textInput.trim());
    setTextInput("");
  }, [textInput, sendMessage]);

  const handleKeyDown = useCallback(
    (e: React.KeyboardEvent) => {
      if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); handleTextSend(); }
    }, [handleTextSend]
  );

  /* ─── STT ───────────────────────────────────────────────────────────── */

  const startRecording = useCallback(() => {
    if (!("webkitSpeechRecognition" in window || "SpeechRecognition" in window)) {
      alert("Speech recognition requires Chrome browser.");
      return;
    }
    const SR = (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;
    const recognition = new SR();
    recognition.continuous = true; // Use continuous so it doesn't cut off on short pauses
    recognition.interimResults = true;
    recognition.lang = "en-IN";

    recognition.onstart = () => {
      setIsRecording(true);
      sttStartRef.current = performance.now();
    };
    recognition.onresult = (event: any) => {
      let final = "", interim = "";
      for (let i = 0; i < event.results.length; i++) {
        const t = event.results[i][0].transcript;
        if (event.results[i].isFinal) final += t + " ";
        else interim += t;
      }
      
      const textToDisplay = final + interim;
      setCurrentTranscript(textToDisplay);
      transcriptRef.current = textToDisplay;
    };
    recognition.onerror = (e: any) => {
      console.warn("STT warning:", e.error); // Warn instead of error to avoid Next.js overlay
      if (e.error !== "no-speech" && e.error !== "network") {
        setIsRecording(false);
      }
    };
    recognition.onend = () => {
      setIsRecording(false);
      if (transcriptRef.current.trim()) {
         const sttMs = Math.round(performance.now() - sttStartRef.current);
         sendMessage(transcriptRef.current.trim(), sttMs);
         setCurrentTranscript("");
         transcriptRef.current = "";
      }
    };
    recognition.start();
    recognitionRef.current = recognition;
  }, []);

  const stopRecording = useCallback(() => {
    recognitionRef.current?.stop();
    setIsRecording(false);
    if (transcriptRef.current.trim()) {
       const sttMs = Math.round(performance.now() - sttStartRef.current);
       sendMessage(transcriptRef.current.trim(), sttMs);
       setCurrentTranscript("");
       transcriptRef.current = "";
    }
  }, [sendMessage]);

  const toggleRecording = useCallback(() => {
    if (isRecording) {
      stopRecording();
    } else {
      window.speechSynthesis.cancel();
      setIsAgentSpeaking(false);
      startRecording();
    }
  }, [isRecording, startRecording, stopRecording]);

  /* ─── TTS ───────────────────────────────────────────────────────────── */

  const speakText = useCallback((text: string) => {
    if (!("speechSynthesis" in window)) return;
    window.speechSynthesis.cancel();
    const utt = new SpeechSynthesisUtterance(text);
    utt.rate = 1.0;
    utt.pitch = 1.0;
    
    // Auto-detect Hindi characters to dynamically swap TTS engine language
    const hasHindi = /[\u0900-\u097F]/.test(text);
    utt.lang = hasHindi ? "hi-IN" : "en-IN";
    
    const voices = window.speechSynthesis.getVoices();
    let preferred;
    
    if (hasHindi) {
      preferred = voices.find((v) => v.lang === "hi-IN" || v.name.toLowerCase().includes("hindi"));
    } else {
      preferred = voices.find(
        (v) => v.name.includes("Rishi") || v.name.includes("Google") || v.name.includes("Microsoft")
      );
    }
    
    if (preferred) utt.voice = preferred;
    utt.onstart = () => setIsAgentSpeaking(true);
    utt.onend = () => setIsAgentSpeaking(false);
    window.speechSynthesis.speak(utt);
  }, []);




  /* ─── Render API data cards ────────────────────────────────────────── */

  const renderApiCards = (msg: Message) => {
    if (!msg.apiData || msg.role !== "assistant") return null;
    const d = msg.apiData;

    // PNR card
    if (d.pnr && d.booking_status) return <PnrCard data={d} />;

    // Train search results
    if (d.trains && Array.isArray(d.trains)) {
      return d.trains.slice(0, 5).map((t: any, i: number) => (
        <TrainCard key={i} train={t} searchDate={d.date} />
      ));
    }

    // Availability
    if (d.availability && !d.trains) {
      return (
        <div className="train-card">
          <div className="train-card-header">
            <span className="train-card-name">{d.train_name}</span>
            <span className="train-card-number">#{d.train_number}</span>
          </div>
          <div style={{ fontSize: 12, color: "var(--text-secondary)", margin: "6px 0" }}>
            {d.from_station} → {d.to_station} | {d.date}
          </div>
          <div className="train-card-avail">
            {Object.entries(d.availability).map(([cls, info]: [string, any]) => (
              <span
                key={cls}
                className={`avail-badge ${
                  info.status === "AVAILABLE" ? "available" : info.status === "RAC" ? "rac" : "waitlist"
                }`}
              >
                {info.class_name || cls}:{" "}
                {info.status === "AVAILABLE" ? `${info.count} seats` : `${info.status} ${info.number || ""}`}
              </span>
            ))}
          </div>
        </div>
      );
    }

    // Fare
    if (d.fares) {
      return (
        <div className="train-card">
          <div className="train-card-header">
            <span className="train-card-name">
              {d.from_station} → {d.to_station}
            </span>
            <span className="train-card-number">{d.distance_km} km</span>
          </div>
          <div className="train-card-avail" style={{ marginTop: 8 }}>
            {Object.entries(d.fares).map(([cls, info]: [string, any]) => (
              <span key={cls} className="avail-badge available">
                {info.class_name}: ₹{info.total_fare}
              </span>
            ))}
          </div>
        </div>
      );
    }

    // Booking
    if (d.booking_status === "INITIATED") {
      return (
        <div className="pnr-card">
          <div className="pnr-card-header">
            <span className="pnr-card-number">PNR: {d.pnr}</span>
            <span className="pnr-status-badge confirmed">Initiated</span>
          </div>
          <div className="pnr-card-details">
            <div className="pnr-detail">
              <span className="pnr-detail-label">Train</span>
              <span className="pnr-detail-value">{d.train_name}</span>
            </div>
            <div className="pnr-detail">
              <span className="pnr-detail-label">Route</span>
              <span className="pnr-detail-value">{d.from_station} → {d.to_station}</span>
            </div>
            <div className="pnr-detail">
              <span className="pnr-detail-label">Class</span>
              <span className="pnr-detail-value">{d.class_name}</span>
            </div>
            <div className="pnr-detail">
              <span className="pnr-detail-label">Total Fare</span>
              <span className="pnr-detail-value" style={{ color: "var(--success)" }}>
                ₹{d.total_fare}
              </span>
            </div>
          </div>
        </div>
      );
    }

    // Schedule
    if (d.schedule && Array.isArray(d.schedule)) {
      return (
        <div className="train-card">
          <div className="train-card-header">
            <span className="train-card-name">{d.train_name}</span>
            <span className="train-card-number">#{d.train_number}</span>
          </div>
          <div style={{ fontSize: 12 }}>
            {d.schedule.slice(0, 8).map((s: any, i: number) => (
              <div key={i} style={{
                display: "flex", justifyContent: "space-between",
                padding: "4px 0", borderBottom: "1px solid var(--border-glass)"
              }}>
                <span style={{ fontWeight: 500 }}>{s.station} ({s.code})</span>
                <span style={{ color: "var(--text-muted)" }}>
                  Arr: {s.arrival} | Dep: {s.departure} | Day {s.day}
                </span>
              </div>
            ))}
            {d.schedule.length > 8 && (
              <div style={{ color: "var(--text-muted)", marginTop: 4 }}>
                ...and {d.schedule.length - 8} more stops
              </div>
            )}
          </div>
        </div>
      );
    }

    // Live Status
    if (d.is_live_status && d.train_number) {
      return <LiveStatusCard data={d} />;
    }

    return null;
  };

  /* ═══════════════════════════════════════════════════════════════════════
     RENDER
     ═══════════════════════════════════════════════════════════════════════ */

  return (
    <>
      <div className="app-background" />
      <div className="app-container">
        {/* Header */}
        <header className="app-header">
          <div className="app-logo">
            <div className="app-logo-icon">🚄</div>
            <div>
              <div className="app-logo-text">RailVoice</div>
              <div className="app-logo-subtitle">AI Railway Assistant</div>
            </div>
          </div>
          <div className="header-status">
            {isAgentSpeaking && (
              <div className="connection-badge" style={{ borderColor: "rgba(16,185,129,0.4)" }}>
                <span style={{ fontSize: 14 }}>🔊</span>
                <span style={{ color: "var(--accent-primary)" }}>Speaking...</span>
              </div>
            )}
            <div className="connection-badge">
              <div className={`connection-dot ${!isConnected ? "disconnected" : ""}`} />
              <span>{isConnected ? "Connected" : "Reconnecting..."}</span>
            </div>
          </div>
        </header>

        <div className="main-content">
          {/* Chat Area */}
          <div className="chat-area">
            <div className="chat-messages">
              {messages.map((msg) => (
                <div key={msg.id}>
                  <div className={`message ${msg.role}`}>
                    <div className="message-avatar">
                      {msg.role === "assistant" ? "🚄" : "👤"}
                    </div>
                    <div>
                      <div className="message-content">{msg.content}</div>
                      {msg.intent && msg.role === "assistant" && (
                        <div className="message-intent-tag">
                          <span>{INTENT_ICONS[msg.intent] || "ℹ️"}</span>
                          <span>{INTENT_LABELS[msg.intent] || msg.intent}</span>
                        </div>
                      )}
                    </div>
                  </div>
                  {renderApiCards(msg)}
                </div>
              ))}

              {streamingText && (
                <div className="message assistant">
                  <div className="message-avatar">🚄</div>
                  <div className="message-content">
                    {streamingText}
                    <span style={{
                      display: "inline-block", width: 6, height: 16,
                      background: "var(--accent-primary)", marginLeft: 2,
                      animation: "pulse 1s ease-in-out infinite", verticalAlign: "text-bottom",
                    }} />
                  </div>
                </div>
              )}

              {isAgentThinking && !streamingText && (
                <div className="message assistant">
                  <div className="message-avatar">🚄</div>
                  <div className="typing-indicator">
                    <div className="typing-dot" />
                    <div className="typing-dot" />
                    <div className="typing-dot" />
                  </div>
                </div>
              )}

              <div ref={chatEndRef} />
            </div>

            {/* Voice Control Bar */}
            <div className="voice-control-bar">
              {inputMode === "voice" ? (
                <>
                  <button
                    className={`mic-button ${isRecording ? "recording" : ""}`}
                    onClick={toggleRecording}
                    title={isRecording ? "Stop recording" : "Start recording"}
                  >
                    {isRecording ? "⏹" : "🎤"}
                  </button>
                  <div className="voice-input-area">
                    {isRecording ? (
                      <>
                        <div className="waveform-container">
                          {Array.from({ length: 8 }).map((_, i) => (
                            <div key={i} className="waveform-bar" />
                          ))}
                        </div>
                        <div className="transcript-preview active">
                          {currentTranscript || "Listening... Try saying 'Search trains from Delhi to Mumbai'"}
                        </div>
                      </>
                    ) : (
                      <>
                        <div className="transcript-preview">
                          Press the mic button or use keyboard mode
                        </div>
                        <div className="voice-hint">
                          Try: &quot;Check PNR 1234567890&quot; or &quot;Show trains from Delhi to Mumbai&quot;
                        </div>
                      </>
                    )}
                  </div>
                </>
              ) : (
                <div className="text-input-area">
                  <input
                    className="text-input"
                    type="text"
                    placeholder="Type your railway query... e.g. 'Trains from Delhi to Mumbai tomorrow'"
                    value={textInput}
                    onChange={(e) => setTextInput(e.target.value)}
                    onKeyDown={handleKeyDown}
                    disabled={!isConnected}
                  />
                  <button
                    className="send-button"
                    onClick={handleTextSend}
                    disabled={!textInput.trim() || !isConnected}
                  >
                    Send
                  </button>
                </div>
              )}
              <button
                className="mode-toggle"
                onClick={() => setInputMode((m) => (m === "voice" ? "text" : "voice"))}
                title={inputMode === "voice" ? "Switch to text" : "Switch to voice"}
              >
                {inputMode === "voice" ? "⌨️" : "🎤"}
              </button>
            </div>
          </div>

          {/* Sidebar */}
          <aside className="sidebar">
            {/* Current Intent */}
            <div className="sidebar-section intent-display">
              <div className="intent-circle" style={{
                borderColor: "var(--railway-green)",
                boxShadow: "0 0 20px rgba(16,185,129,0.15)",
              }}>
                {INTENT_ICONS[currentIntent] || "🚄"}
              </div>
              <div className="intent-label">
                {INTENT_LABELS[currentIntent] || "Ready"}
              </div>
              <div className="intent-description">
                Last detected intent
              </div>
              {Object.keys(lastEntities).length > 0 && (
                <EntityTags entities={lastEntities} />
              )}
            </div>


            {/* Info */}
            <div className="sidebar-section" style={{ marginTop: "auto" }}>
              <div style={{
                fontSize: 11, color: "var(--text-muted)", lineHeight: 1.6, textAlign: "center",
              }}>
                RailVoice is a demo voice agent for Indian Railways inquiries.
                Powered by fine-tuned SLMs via{" "}
                <strong style={{ color: "var(--text-secondary)" }}>Oumi</strong>.
                Built for Eclipse 6.0 Hackathon.
              </div>
            </div>
          </aside>
        </div>
      </div>
    </>
  );
}