import requests
import logging
from config import Config # Use Config for API key

logger = logging.getLogger(__name__)

def get_weather(city_name="Bengaluru", country_code="IN", units="metric"):
    """
    Fetches current weather data for a given city using OpenWeatherMap.
    """
    base_url = "http://api.openweathermap.org/data/2.5/weather"
    params = {
        "q": f"{city_name},{country_code}",
        "appid": Config.OPENWEATHERMAP_API_KEY,
        "units": units # 'metric' for Celsius, 'imperial' for Fahrenheit
    }

    if not Config.OPENWEATHERMAP_API_KEY or Config.OPENWEATHERMAP_API_KEY == 'YOUR_OPENWEATHERMAP_API_KEY_HERE':
        logger.warning("OpenWeatherMap API key not configured. Cannot fetch weather data.")
        return None

    try:
        response = requests.get(base_url, params=params, timeout=10)
        response.raise_for_status() # Raise HTTPError for bad responses (4xx or 5xx)
        data = response.json()

        if data and data.get('main') and data.get('weather'):
            weather_info = {
                "city": data['name'],
                "temperature": data['main']['temp'],
                "feels_like": data['main']['feels_like'],
                "description": data['weather'][0]['description'].capitalize(),
                "main_condition": data['weather'][0]['main'], # e.g., "Rain", "Clouds", "Clear"
                "weather_id": data['weather'][0]['id'], # OpenWeatherMap condition code
                "icon": data['weather'][0]['icon'], # For weather icons
                "humidity": data['main']['humidity'],
                "wind_speed": data['wind']['speed'],
            }
            logger.info(f"Successfully fetched weather for {city_name}.")
            return weather_info
        else:
            logger.warning(f"Could not parse weather data for {city_name}: {data}")
            return None
    except requests.exceptions.RequestException as e:
        logger.error(f"Error fetching weather for {city_name}: {e}")
        return None
    except Exception as e:
        logger.error(f"An unexpected error occurred in get_weather for {city_name}: {e}", exc_info=True)
        return None

def get_weather_suggestion(weather_data):
    """
    Generates a weather-based suggestion based on OpenWeatherMap data.
    """
    if not weather_data:
        return ""

    temp = weather_data['temperature']
    # main_condition = weather_data['main_condition'] # Not used directly in current logic, but available
    weather_id = weather_data['weather_id']

    suggestion = "Have a great day!"

    # Weather condition suggestions (based on OpenWeatherMap IDs)
    # See: https://openweathermap.org/weather-conditions
    if 200 <= weather_id < 600: # Thunderstorm, Drizzle, Rain
        suggestion = "Looks like rain! Don't forget your umbrella or raincoat."
    elif 600 <= weather_id < 700: # Snow
        suggestion = "It's snowing! Bundle up if you're heading out."
    elif 701 <= weather_id < 782: # Atmosphere (Mist, Smoke, Haze, Fog, Sand, Dust, Ash, Squall, Tornado)
        if weather_id in [701, 741]: # Mist, Fog
            suggestion = "Visibility might be low due to mist/fog. Drive safely!"
        else:
            suggestion = "Be aware of unusual atmospheric conditions today."
    elif weather_id == 800: # Clear sky
        if temp >= 30:
            suggestion = "Beautiful clear skies! Remember to stay hydrated and use sunscreen."
        elif temp <= 15:
            suggestion = "Clear but chilly. Dress warmly!"
        else:
            suggestion = "Enjoy the clear skies today!"
    elif 801 <= weather_id < 805: # Clouds
        if temp >= 30:
            suggestion = "It's cloudy but still warm. Stay cool!"
        elif temp <= 15:
            suggestion = "Cloudy and cool. A warm jacket might be a good idea."
        else:
            suggestion = "Partly cloudy today. A pleasant day ahead!"

    return suggestion

if __name__ == '__main__':
    # Example usage for testing
    logging.basicConfig(level=logging.INFO)
    weather = get_weather("Bengaluru", "IN")
    if weather:
        print(f"Weather in {weather['city']}: {weather['temperature']}°C, {weather['description']}")
        print(f"Suggestion: {get_weather_suggestion(weather)}")
    else:
        print("Failed to get weather.")