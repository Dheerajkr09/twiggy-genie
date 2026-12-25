import time
import httpx
from datetime import datetime, timedelta
from typing import Dict, Any, Optional

# In-memory cache: (lat, lng) -> (timestamp, data)
_WEATHER_CACHE: Dict[str, Any] = {}
CACHE_TTL = 600  # 10 minutes

def get_ist_now():
    # IST is UTC + 5.5 hours
    return datetime.utcnow() + timedelta(hours=5, minutes=30)

def get_time_slot(dt: datetime) -> str:
    hour = dt.hour
    if 5 <= hour < 11:
        return "Breakfast"
    elif 11 <= hour < 16:
        return "Lunch"
    elif 16 <= hour < 19:
        return "Evening Snacks"
    elif 19 <= hour < 23:
        return "Dinner"
    else:
        return "Late Night"

async def fetch_weather(lat: float, lng: float) -> Optional[Dict[str, Any]]:
    cache_key = f"{lat:.2f}_{lng:.2f}"
    now = time.time()
    
    if cache_key in _WEATHER_CACHE:
        ts, data = _WEATHER_CACHE[cache_key]
        if now - ts < CACHE_TTL:
            return data

    url = f"https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lng}&current_weather=true"
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.get(url)
            if resp.status_code == 200:
                weather_data = resp.json().get("current_weather", {})
                _WEATHER_CACHE[cache_key] = (now, weather_data)
                return weather_data
    except Exception:
        pass
    return None

def get_suggested_prompt(time_slot: str, weather_code: Optional[int], temp: Optional[float], diet: str, budget: Optional[int] = None) -> str:
    # Basic mapping: codes 61, 63, 65 are rain. 0 is clear.
    is_rainy = weather_code in [61, 63, 65, 80, 81, 82] if weather_code is not None else False
    is_cold = temp < 20 if temp is not None else False
    
    diet_prefix = "Vegetarian " if diet == "veg" else ("Jain " if diet == "jain" else "")
    budget_suffix = f" under ₹{budget}" if budget else ""
    
    if is_rainy:
        return f"Order some hot {diet_prefix}snacks{budget_suffix} for this rainy {time_slot}"
    if is_cold:
        return f"Recommend some warm {diet_prefix}comfort food{budget_suffix} for {time_slot}"
    
    if time_slot == "Breakfast":
        return f"What's a healthy {diet_prefix}breakfast{budget_suffix} today?"
    if time_slot == "Lunch":
        lunch_cap = budget or 400
        return f"Suggest a fulfilling {diet_prefix}lunch under ₹{lunch_cap}"
    if time_slot == "Evening Snacks":
        if budget:
            return f"Kuch light {diet_prefix}evening snack ₹{budget} ke andar order karo"
        return f"Kuch light {diet_prefix}evening snack order karo"
    if time_slot == "Dinner":
        return f"Plan a nice {diet_prefix}dinner{budget_suffix} for me"
    
    return f"I'm hungry, suggest some {diet_prefix}food{budget_suffix} for {time_slot}"

async def get_context_context(user: Any) -> Dict[str, Any]:
    ist_now = get_ist_now()
    time_slot = get_time_slot(ist_now)
    weather = await fetch_weather(user.lat, user.lng)
    
    temp = weather.get("temperature") if weather else None
    code = weather.get("weathercode") if weather else None
    budget = getattr(user, "default_budget", None)
    
    # Simple weather description
    weather_desc = "Clear"
    if code is not None:
        if code in [61, 63, 65, 80, 81, 82]: weather_desc = "Rainy"
        elif code > 0: weather_desc = "Cloudy"

    suggested = get_suggested_prompt(time_slot, code, temp, user.diet, budget=budget)
    
    greeting = "Good Morning"
    if 12 <= ist_now.hour < 17: greeting = "Good Afternoon"
    elif 17 <= ist_now.hour < 21: greeting = "Good Evening"
    elif ist_now.hour >= 21 or ist_now.hour < 5: greeting = "Hi there"

    return {
        "city": user.city,
        "time_slot": time_slot,
        "weather": weather_desc,
        "temperature_c": temp,
        "default_budget": budget,
        "greeting": greeting,
        "suggested_prompt": suggested
    }
