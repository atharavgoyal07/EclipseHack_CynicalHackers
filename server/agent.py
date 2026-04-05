"""
RailVoice SLM Agent — Multi-SLM Pipeline (Groq Backend)
Pipeline: STT → Guardrail + Router (parallel) → Entity Extractor → IRCTC API → Response Generator → TTS
Uses Groq for ultra-fast inference via OpenAI-compatible API.
"""

import asyncio
import json
import time
import traceback
from datetime import datetime, timedelta

from openai import AsyncOpenAI

from config import (
    GROQ_API_KEY,
    GROQ_BASE_URL,
    LLM_MODEL,
    CLASSIFIER_MODEL,
    GUARDRAIL_PROMPT,
    ROUTER_PROMPT,
    ENTITY_EXTRACTOR_PROMPT,
    RESPONSE_GENERATOR_PROMPT,
    UNSAFE_RESPONSE,
    GREETING,
    STATION_CODES,
    DEFAULT_VOICE_PARAMS,
)
from irctc_api import (
    get_pnr_status,
    search_trains,
    check_availability,
    get_fare,
    get_schedule,
    get_live_status,
    initiate_booking,
)
from memory import MemoryManager


class LatencyTracker:
    """Tracks stage-by-stage latency for the dashboard."""

    def __init__(self):
        self.stages: dict[str, float] = {}
        self._start_time = time.time()

    def mark(self, stage: str):
        self.stages[stage] = round((time.time() - self._start_time) * 1000, 1)

    def get_report(self) -> dict:
        return {
            "classifiers_ms": self.stages.get("classifiers"),
            "entity_extraction_ms": self.stages.get("entity_extraction"),
            "api_call_ms": self.stages.get("api_call"),
            "llm_first_token_ms": self.stages.get("llm_first_token"),
            "total": self.stages.get("total"),
        }


class RailVoiceAgent:
    """Orchestrates the multi-SLM railway voice agent pipeline using Groq."""

    def __init__(self, memory: MemoryManager):
        self.memory = memory
        self.client = AsyncOpenAI(
            api_key=GROQ_API_KEY,
            base_url=GROQ_BASE_URL,
        )

    @staticmethod
    def _normalize_text(text: str) -> str:
        """Pre-process text to fix common input issues like spaced PNR numbers."""
        import re
        def join_digit_groups(match):
            return match.group(0).replace(" ", "")

        # A PNR is 10 digits that might be separated by spaces.
        # Find exactly 10 digits with spaces in between, but not surrounded by digits.
        text = re.sub(r'(?<!\d)(?:\d\s*){9}\d(?!\d)', join_digit_groups, text)
        return text

    @staticmethod
    def _is_pnr_query(text: str) -> tuple[bool, str]:
        """Detect if text contains a PNR number (10 consecutive digits)."""
        import re
        # Find 10-digit numbers in the text
        match = re.search(r'\b(\d{10})\b', text)
        if match:
            return True, match.group(1)
        return False, ""

    # ─── Classifier: Guardrail ────────────────────────────────────────────

    async def _classify_guardrail(self, text: str) -> str:
        """Returns SAFE or UNSAFE."""
        try:
            response = await self.client.chat.completions.create(
                model=CLASSIFIER_MODEL,
                messages=[
                    {"role": "system", "content": GUARDRAIL_PROMPT},
                    {"role": "user", "content": text},
                ],
                temperature=0,
                max_tokens=10,
            )
            result = response.choices[0].message.content.strip().upper()
            return "UNSAFE" if "UNSAFE" in result else "SAFE"
        except Exception as e:
            print(f"Guardrail error: {e}")
            return "SAFE"  # Fail open

    # ─── Classifier: Intent Router ────────────────────────────────────────

    async def _classify_intent(self, text: str, context: list = None) -> str:
        """Returns the intent category."""
        prompt_text = text
        if context:
            last_intent = None
            for msg in reversed(context):
                if msg.get("intent") and msg.get("intent") not in ["error", "greeting", "general"]:
                    last_intent = msg["intent"]
                    break
                    
            is_mid_flow = False
            if len(context) >= 2 and context[-2]["role"] == "assistant":
                if "?" in context[-2]["content"]:
                    is_mid_flow = True

            history = "\n".join([f"{msg['role']}: {msg['content']}" for msg in context[-3:]])
            if history.strip():
                prompt_text = f"CONVERSATION HISTORY:\n{history}\n\n"
                if last_intent and is_mid_flow:
                    prompt_text += f"[ONGOING INTENT]: {last_intent}\n"
                prompt_text += f"CURRENT QUERY: {text}\n(Classify the CURRENT QUERY's intent based on the flow.)"

        try:
            response = await self.client.chat.completions.create(
                model=CLASSIFIER_MODEL,
                messages=[
                    {"role": "system", "content": ROUTER_PROMPT},
                    {"role": "user", "content": prompt_text},
                ],
                temperature=0,
                max_tokens=20,
            )
            result = response.choices[0].message.content.strip().lower()
            valid = ["pnr_status", "seat_availability", "train_search",
                     "fare_inquiry", "train_schedule", "train_status", "booking", "general", "greeting"]
            for intent in valid:
                if intent in result:
                    return intent
            return "general"
        except Exception as e:
            print(f"Router error: {e}")
            return "general"

    # ─── Entity Extractor ─────────────────────────────────────────────────

    async def _extract_entities(self, text: str, context: list = None) -> dict:
        """Extract structured entities as a JSON object, utilizing conversation context."""
        today = datetime.now().strftime("%Y-%m-%d")
        tomorrow = (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d")

        augmented_prompt = (
            ENTITY_EXTRACTOR_PROMPT
            + f"\n\nToday's date is {today}. Tomorrow is {tomorrow}."
        )
        prompt_text = text
        if context:
            history = "\n".join([f"{msg['role']}: {msg['content']}" for msg in context[-6:-1]])
            if history.strip():
                prompt_text = f"CONVERSATION HISTORY:\n{history}\n\nCURRENT QUERY: {text}"

        try:
            response = await self.client.chat.completions.create(
                model=LLM_MODEL,
                messages=[
                    {"role": "system", "content": augmented_prompt},
                    {"role": "user", "content": prompt_text},
                ],
                response_format={"type": "json_object"},
                temperature=0,
                max_tokens=300,
            )
            raw = response.choices[0].message.content.strip()

            # Parse JSON from response
            try:
                if "```" in raw:
                    raw = raw.split("```")[1]
                    if raw.startswith("json"):
                        raw = raw[4:]
                entities = json.loads(raw)
            except json.JSONDecodeError:
                start = raw.find("{")
                end = raw.rfind("}") + 1
                if start != -1 and end > start:
                    try:
                        entities = json.loads(raw[start:end])
                    except json.JSONDecodeError:
                        entities = {}
                else:
                    entities = {}

            entities = self._resolve_stations(entities)
            return entities

        except Exception as e:
            print(f"Entity extraction error: {e}")
            return {}

    def _resolve_stations(self, entities: dict) -> dict:
        """Convert station names to standard codes."""
        for field in ["origin", "destination"]:
            val = entities.get(field)
            if val and isinstance(val, str):
                lower = val.lower().strip()
                if lower in STATION_CODES:
                    entities[field] = STATION_CODES[lower]
                elif len(val) <= 5 and val.upper() == val:
                    entities[field] = val.upper()
                else:
                    for name, code in STATION_CODES.items():
                        if name in lower or lower in name:
                            entities[field] = code
                            break
        return entities

    # ─── API Dispatcher ───────────────────────────────────────────────────

    def _call_api(self, intent: str, entities: dict) -> dict:
        """Call the appropriate IRCTC API based on intent + extracted entities."""
        try:
            if intent == "pnr_status":
                pnr = entities.get("pnr", "")
                if not pnr:
                    return {"error": "No PNR number provided", "need_info": "pnr"}
                return get_pnr_status(str(pnr))

            elif intent == "train_search":
                origin = entities.get("origin")
                dest = entities.get("destination")
                if not origin or not dest:
                    missing = []
                    if not origin: missing.append("origin station")
                    if not dest: missing.append("destination station")
                    return {"error": f"Missing: {', '.join(missing)}", "need_info": missing}
                return search_trains(origin, dest, entities.get("date"))

            elif intent == "seat_availability":
                train_num = entities.get("train_number")
                if train_num:
                    return check_availability(
                        str(train_num),
                        entities.get("travel_class"),
                        entities.get("date"),
                        entities.get("quota", "GN"),
                        entities.get("origin"),
                        entities.get("destination"),
                    )
                origin = entities.get("origin")
                dest = entities.get("destination")
                if origin and dest:
                    return search_trains(origin, dest, entities.get("date"))
                return {"error": "Please provide train number or origin-destination",
                        "need_info": ["train_number", "origin", "destination"]}

            elif intent == "fare_inquiry":
                return get_fare(
                    entities.get("train_number"),
                    entities.get("travel_class"),
                    entities.get("origin"),
                    entities.get("destination"),
                )

            elif intent == "train_schedule":
                train_num = entities.get("train_number")
                if not train_num:
                    return {"error": "Please provide the train number",
                            "need_info": ["train_number"]}
                return get_schedule(str(train_num))

            elif intent == "train_status":
                train_num = entities.get("train_number")
                if not train_num:
                    return {"error": "Which train number would you like to check the live status for?",
                            "need_info": ["train_number"]}
                return get_live_status(str(train_num))

            elif intent == "booking":
                train_num = entities.get("train_number")
                travel_class = entities.get("travel_class")
                origin = entities.get("origin")
                dest = entities.get("destination")
                num_passengers = entities.get("num_passengers")
                
                if not origin or not dest:
                    return {"error": "Where are you starting from and what is your destination?", "need_info": ["origin station", "destination station"]}
                if not num_passengers:
                    return {"error": "How many passengers are travelling?", "need_info": ["number of passengers"]}
                if not entities.get("date"):
                    return {"error": "What is the date of your journey?", "need_info": ["date"]}
                if not travel_class:
                    return {"error": "Which travel class would you prefer? (e.g., 3AC, Sleeper)", "need_info": ["travel class"]}
                if not train_num:
                    search_res = search_trains(origin, dest, entities.get("date"))
                    trains = search_res.get("trains", [])
                    msg = "Here are the available trains. Could you please provide the train number you'd like to book?" if trains else "I couldn't find any trains for that route, but what train number did you want to book?"
                    return {
                        "error": msg,
                        "need_info": ["train number"],
                        "trains": trains,
                        "date": search_res.get("date", entities.get("date"))
                    }
                            
                return initiate_booking(
                    str(train_num), str(travel_class), origin, dest,
                    entities.get("date"),
                    int(num_passengers),
                    entities.get("quota", "GN"),
                )

            else:
                return {"info": "general_query"}

        except Exception as e:
            return {"error": str(e)}

    # ─── Main Pipeline ────────────────────────────────────────────────────

    async def process_message(self, session_id: str, user_text: str, stt_latency: float = 0):
        """
        Full pipeline: Guardrail + Router → Entity Extractor → API Call → Response Generator.
        Yields events to send over WebSocket.
        """
        tracker = LatencyTracker()

        # ── Pre-processing: normalize spaced PNR numbers ──
        user_text = self._normalize_text(user_text)

        # Save user message
        await self.memory.add_message(session_id, "user", user_text)

        try:
            # ── Check if this is a bare PNR number ──
            is_pnr, pnr_number = self._is_pnr_query(user_text)

            # ── Fetch Context early ──
            context = await self.memory.get_context(session_id)

            # ── Step 1: Parallel classifiers (Guardrail + Router) ──
            guardrail_result, intent = await asyncio.gather(
                self._classify_guardrail(user_text),
                self._classify_intent(user_text, context),
            )
            tracker.mark("classifiers")

            # Override intent if we detected a PNR number
            if is_pnr:
                intent = "pnr_status"
                guardrail_result = "SAFE"  # PNR lookups are always safe

            yield {
                "type": "classification",
                "intent": intent,
                "guardrail": guardrail_result,
                "latency": {"stt_ms": stt_latency, "classifiers_ms": tracker.stages["classifiers"]},
                "voice_params": DEFAULT_VOICE_PARAMS,
            }

            # ── Guardrail check ──
            if guardrail_result == "UNSAFE":
                yield {"type": "response", "text": UNSAFE_RESPONSE, "intent": intent}
                await self.memory.add_message(session_id, "assistant", UNSAFE_RESPONSE, intent=intent)
                return

            # ── Handle greetings directly ──
            if intent == "greeting":
                greeting = ("Hello! I'm RailVoice, your railway assistant. I can help you check "
                           "PNR status, search for trains, check seat availability, get fares, or "
                           "assist with bookings. What would you like to do?")
                yield {"type": "response", "text": greeting, "intent": intent}
                await self.memory.add_message(session_id, "assistant", greeting, intent=intent)
                return

            # ── Step 2: Entity Extraction ──
            new_entities = await self._extract_entities(user_text, context)
            await self.memory.update_session_entities(session_id, new_entities)
            entities = await self.memory.get_session_entities(session_id)
            tracker.mark("entity_extraction")

            yield {
                "type": "entities",
                "entities": entities,
                "intent": intent,
                "latency": {"entity_extraction_ms": tracker.stages["entity_extraction"]},
            }

            # ── Step 3: API Call & Logic ──
            api_result = self._call_api(intent, entities)
            tracker.mark("api_call")

            yield {
                "type": "api_result",
                "intent": intent,
                "data": api_result,
                "latency": {"api_call_ms": tracker.stages["api_call"]},
            }

            # ── Step 4: Response Generation (Streaming) ──
            api_context = json.dumps(api_result, indent=2, default=str)

            messages = [
                {"role": "system", "content": RESPONSE_GENERATOR_PROMPT},
            ]

            messages.append({
                "role": "user",
                "content": (
                    f"User query: \"{user_text}\"\n"
                    f"Detected intent: {intent}\n"
                    f"API response:\n{api_context}\n\n"
                    f"CRITICAL INSTRUCTION: If User query is purely English, output purely English. If User query is Hindi/Hinglish, output pure Devanagari Hindi. Speak naturally."
                ),
            })

            full_response = ""
            first_token = True

            stream = await self.client.chat.completions.create(
                model=LLM_MODEL,
                messages=messages,
                stream=True,
                temperature=0.7,
                max_tokens=250,
            )

            async for chunk in stream:
                delta = chunk.choices[0].delta
                if delta.content:
                    if first_token:
                        tracker.mark("llm_first_token")
                        first_token = False
                    full_response += delta.content
                    yield {"type": "token", "text": delta.content, "done": False}

            # Final token signal
            yield {"type": "token", "text": "", "done": True}
            tracker.mark("total")

            # Send final latency
            yield {"type": "latency_final", "latency": tracker.get_report()}

            # Save assistant message
            await self.memory.add_message(session_id, "assistant", full_response, intent=intent)

        except Exception as e:
            traceback.print_exc()
            error_msg = "Sorry, I encountered an error processing your request. Please try again."
            if "api_key" in str(e).lower() or "auth" in str(e).lower():
                error_msg = "API key not configured. Please set the GROQ_API_KEY environment variable."
            yield {"type": "response", "text": error_msg, "intent": "error"}
