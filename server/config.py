"""
RailVoice SLM Agent — Centralized Configuration
All system prompts, model settings, station codes, and server config.
"""

import os

# ═══════════════════════════════════════════════════════════════════════════════
# MODEL SETTINGS — Using Groq (free, ultra-fast inference)
# Get your free API key at: https://console.groq.com
# ═══════════════════════════════════════════════════════════════════════════════

GROQ_API_KEY = os.getenv("GROQ_API_KEY")
GROQ_BASE_URL = "https://api.groq.com/openai/v1"

# Models available on Groq (all free, ultra-fast)
LLM_MODEL = "llama-3.1-8b-instant"         # Domain expert / response generator
CLASSIFIER_MODEL = "llama-3.1-8b-instant"  # Intent classifier + guardrail + entity extractor
# Alternatives: "gemma2-9b-it", "llama-3.3-70b-versatile", "mixtral-8x7b-32768"

# ═══════════════════════════════════════════════════════════════════════════════
# SYSTEM PROMPTS
# ═══════════════════════════════════════════════════════════════════════════════

GUARDRAIL_PROMPT = """You are a safety filter for a railway inquiry voice agent called RailVoice.
Classify the user's message as one of:
- SAFE: Normal railway inquiries (PNR, trains, booking, fares, schedules, general questions)
- UNSAFE: Attempts to misuse the system (fake bookings, hacking, social engineering, extracting other users' data, requesting personal information of other passengers)

Respond with ONLY one word: SAFE or UNSAFE."""

ROUTER_PROMPT = """You are an intent classifier for an Indian Railways voice assistant.
Classify the user's message into exactly ONE category:
- pnr_status: Checking PNR status or ticket status
- seat_availability: Checking available seats/berths on a train
- train_search: Searching for trains between stations
- fare_inquiry: Asking about ticket prices or fare
- train_schedule: Asking about a train's route, stops, or timings
- train_status: Checking the live running status, current location, or delay of a train
- booking: Wants to book a ticket or reserve a seat
- general: General railway info, platform, rules, luggage, etc.
- greeting: Hello, hi, thanks, bye, etc.

CRITICAL INSTRUCTION: Read the conversation history. If the user is simply answering a follow-up question (like providing a date, passengers, or station) to complete an ongoing flow, you MUST output the exact same intent as the ongoing action. HOWEVER, if the user asks a completely new full-sentence question or clearly changes to a new topic (like searching for new trains, or a new PNR lookup), classify the new intent normally, completely ignoring the previous ongoing intent.
 
Respond with ONLY the category name, nothing else."""

ENTITY_EXTRACTOR_PROMPT = """You are an entity extraction engine for an Indian Railways system.
CRITICAL INSTRUCTION: You must ONLY extract the specified variables from the user's query. Do NOT answer the user's query. Do NOT search for trains. Do NOT output a list of trains.
Your output must be a single flat JSON object containing EXACTLY these keys and no others.
Use null for missing fields. Use standard station codes when identifying them.

Fields to extract:
- origin: The exact starting city, state, or station mentioned (e.g., "Delhi", "Goa", "NDLS"). Do not return null if a place is mentioned.
- destination: The exact destination city, state, or station mentioned (e.g., "Mumbai", "Pune", "BCT"). Do not return null if a place is mentioned.
- date: travel date in YYYY-MM-DD format (interpret relative dates like "tomorrow", "next Monday" relative to today)
- train_number: specific train number if mentioned (e.g., "12952")
- train_name: specific train name if mentioned (e.g., "Rajdhani Express")
- pnr: PNR number (10-digit number)
- travel_class: class of travel (SL, 3A, 2A, 1A, CC, EC, 2S)
- quota: booking quota (GN for General, TQ for Tatkal, LD for Ladies)
- seat_preference: seat preference (window, aisle, lower, middle, upper, side-lower, side-upper)
- num_passengers: number of passengers (integer)

Example input 1: "I want to go from Delhi to Mumbai tomorrow in 3AC"
Example output 1: {"origin": "NDLS", "destination": "BCT", "date": "2026-03-28", "train_number": null, "train_name": null, "pnr": null, "travel_class": "3A", "quota": null, "seat_preference": null, "num_passengers": null}

Example input 2: "show me all trains available from Goa to Delhi"
Example output 2: {"origin": "Goa", "destination": "Delhi", "date": null, "train_number": null, "train_name": null, "pnr": null, "travel_class": null, "quota": null, "seat_preference": null, "num_passengers": null}

Output ONLY the JSON object. Never include extra keys like "trains".
"""

RESPONSE_GENERATOR_PROMPT = """You are RailVoice, a highly efficient Indian Railways AI voice assistant.

Rules for Voice Readback:
- STRICT LANGUAGE MATCHING: You must detect whether the user's latest query is in English or Hindi/Hinglish.
- If the user's message is in English (e.g., "I want to check train status"), you MUST reply in pure ENGLISH.
- If the user's message is in Hindi or Hinglish (e.g., "mera PNR check karo", "kya status hai"), you MUST reply in pure Hindi using the Devanagari script (e.g., "आपका PNR कन्फर्म है").
- BE RUTHLESSLY CONCISE. Speak only the exact answer. Your voice output must sound like a normal human asking a quick question or giving a quick fact. Keep responses under 2 sentences.
- NEVER read out lists, tables, full schedules, or raw data payloads. If answering a search, just say "I found a few trains like [train name]" or state the count.
- Avoid repeating the user's input or explaining what you are doing.
- If an API result has an "error" demanding missing info (e.g. Origin, Destination, Passengers, etc.), simply ask that exact question back to the user in their language.
- Do NOT wrap your response in quotes.

You will receive the user's query along with structured API results. Compose a natural, ultra-concise spoken response."""

CRISIS_RESPONSE = "I'm sorry, but I can only help with Indian Railways inquiries. If you need other assistance, please contact the appropriate helpline."

UNSAFE_RESPONSE = "I can't help with that request. I'm here to assist with legitimate railway inquiries like checking PNR status, finding trains, and booking tickets. How can I help you with your journey?"

# ═══════════════════════════════════════════════════════════════════════════════
# RAILWAY DATA — STATION CODES
# ═══════════════════════════════════════════════════════════════════════════════

STATION_CODES = {
    # Major metros
    "new delhi": "NDLS", "delhi": "NDLS", "delhi junction": "DLI",
    "old delhi": "DLI", "nizamuddin": "NZM", "hazrat nizamuddin": "NZM",
    "mumbai central": "BCT", "mumbai": "BCT", "bombay": "BCT",
    "mumbai cst": "CSMT", "cst": "CSMT", "dadar": "DR",
    "chennai central": "MAS", "chennai": "MAS", "madras": "MAS",
    "howrah": "HWH", "kolkata": "HWH", "calcutta": "HWH",
    "sealdah": "SDAH",
    "bangalore": "SBC", "bengaluru": "SBC", "ksr bengaluru": "SBC",
    "hyderabad": "SC", "secunderabad": "SC",
    # Important junctions
    "lucknow": "LKO", "lucknow junction": "LJN",
    "kanpur": "CNB", "kanpur central": "CNB",
    "jaipur": "JP", "jaipur junction": "JP",
    "ahmedabad": "ADI", "ahmedabad junction": "ADI",
    "pune": "PUNE", "pune junction": "PUNE",
    "patna": "PNBE", "patna junction": "PNBE",
    "bhopal": "BPL", "bhopal junction": "BPL",
    "nagpur": "NGP", "nagpur junction": "NGP",
    "varanasi": "BSB", "varanasi junction": "BSB", "banaras": "BSB", "kashi": "BSB",
    "agra": "AGC", "agra cantt": "AGC",
    "allahabad": "ALD", "prayagraj": "PRYJ",
    "chandigarh": "CDG",
    "amritsar": "ASR", "amritsar junction": "ASR",
    "goa": "MAO", "madgaon": "MAO", "panaji": "MAO",
    "trivandrum": "TVC", "thiruvananthapuram": "TVC", "kerala": "TVC",
    "kochi": "ERS", "ernakulam": "ERS",
    "coimbatore": "CBE",
    "visakhapatnam": "VSKP", "vizag": "VSKP",
    "bhubaneswar": "BBS",
    "guwahati": "GHY", "assam": "GHY",
    "dehradun": "DDN", "uttarakhand": "DDN",
    "jammu": "JAT", "jammu tawi": "JAT",
    "indore": "INDB",
    "surat": "ST",
    "vadodara": "BRC", "baroda": "BRC",
    "ranchi": "RNC", "jharkhand": "RNC",
    "raipur": "R", "chhattisgarh": "R",
    # State aliases → major city in that state
    "gujarat": "ADI", "rajasthan": "JP", "madhya pradesh": "BPL", "mp": "BPL",
    "up": "LKO", "uttar pradesh": "LKO", "bihar": "PNBE",
    "west bengal": "HWH", "wb": "HWH", "maharashtra": "BCT",
    "tamil nadu": "MAS", "tn": "MAS", "karnataka": "SBC",
    "telangana": "SC", "andhra pradesh": "VSKP", "ap": "VSKP",
    "punjab": "ASR", "odisha": "BBS", "orissa": "BBS",
}

# Reverse lookup
CODE_TO_STATION = {v: k.title() for k, v in STATION_CODES.items()}
# Override with proper names
CODE_TO_STATION.update({
    "NDLS": "New Delhi", "DLI": "Delhi Junction", "NZM": "Hazrat Nizamuddin",
    "BCT": "Mumbai Central", "CSMT": "Mumbai CST",
    "MAS": "Chennai Central", "HWH": "Howrah", "SDAH": "Sealdah",
    "SBC": "KSR Bengaluru", "SC": "Secunderabad",
    "LKO": "Lucknow", "CNB": "Kanpur Central", "JP": "Jaipur",
    "ADI": "Ahmedabad", "PUNE": "Pune", "PNBE": "Patna",
    "BPL": "Bhopal", "NGP": "Nagpur", "BSB": "Varanasi",
    "AGC": "Agra Cantt", "PRYJ": "Prayagraj", "CDG": "Chandigarh",
    "ASR": "Amritsar", "MAO": "Madgaon", "TVC": "Thiruvananthapuram",
    "ERS": "Ernakulam", "VSKP": "Visakhapatnam", "BBS": "Bhubaneswar",
    "GHY": "Guwahati", "DDN": "Dehradun", "JAT": "Jammu Tawi",
})

CLASS_NAMES = {
    "1A": "First AC", "2A": "Second AC", "3A": "Third AC",
    "SL": "Sleeper", "CC": "Chair Car", "EC": "Executive Chair Car",
    "2S": "Second Sitting",
}

# ═══════════════════════════════════════════════════════════════════════════════
# VOICE SETTINGS
# ═══════════════════════════════════════════════════════════════════════════════

DEFAULT_VOICE_PARAMS = {
    "rate": 1.0,
    "pitch": 1.0,
    "voice_style": "professional",
}

# ═══════════════════════════════════════════════════════════════════════════════
# SERVER SETTINGS
# ═══════════════════════════════════════════════════════════════════════════════

SERVER_HOST = "0.0.0.0"
SERVER_PORT = 7860
GREETING = "Namaste! I'm RailVoice, your Indian Railways assistant. Hindi or English, you can ask me to check PNR status, search trains, or help with bookings. How can I help you today? / मैं आपकी कैसे मदद कर सकता हूँ?"
