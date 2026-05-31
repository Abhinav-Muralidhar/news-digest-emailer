import google.generativeai as genai
import logging
import json
from config import Config # Import Config for API key

logger = logging.getLogger(__name__)

genai.configure(api_key=Config.GEMINI_API_KEY)

# Use a specific model that's good for text generation
GEMINI_MODEL = 'gemini-3.1-flash-lite'

def summarize_digest_and_quote(articles_list):
    """
    Generates a single prompt for Gemini to produce a motivational quote
    and a concise, categorized, bulleted summary of multiple news articles.

    Args:
        articles_list (list of dict): Each dict should contain 'title' and 'snippet'.
                                      'url' is also good for context but not explicitly included in the summary.
    Returns:
        tuple: (motivational_quote_str, categorized_news_summary_dict)
               Returns (default_quote, default_summary_dict) if generation fails or no articles.
    """
    default_quote = "Embrace the quiet moments and find strength in simplicity."
    default_summary_dict = {"General News": ["No new articles found today based on your preferences."]}

    if not articles_list:
        return default_quote, default_summary_dict

    prompt_parts = []

    # Part 1: Request for a motivational quote
    prompt_parts.append("First, provide a concise, uplifting daily thought or motivational quote. Make it brief and impactful. Do NOT include any special characters or titles for the quote.")
    prompt_parts.append("\n\n---SEPARATOR---\n\n") # Distinct separator

    # Part 2: Request for news summary in a structured JSON format
    prompt_parts.append("Next, here is a list of news articles. For each article, a title and a short snippet (or description) are provided:")

    for i, article in enumerate(articles_list):
        prompt_parts.append(f"\nArticle {i+1}:")
        prompt_parts.append(f"Title: {article.get('title', 'N/A')}")
        content = article.get('snippet')
        if not content and article.get('description'):
            content = article['description']
        
        if content:
            content = content.replace('\n', ' ').replace('\r', '').strip()
            prompt_parts.append(f"Snippet: {content[:700]}...") # Increased snippet length for better context
        else:
            prompt_parts.append("Snippet: [Content not available]")

    prompt_parts.append("\n\nPlease provide a concise, categorized, bulleted summary of the main news from these articles. Combine related points under appropriate categories (e.g., 'Technology', 'Politics', 'Sports', 'World News', 'Business', 'Science', 'Health', 'Entertainment', 'Local News'). Focus on key events and developments across all articles. Do NOT include article URLs or individual snippets in the final summary.")
    prompt_parts.append("Your news summary MUST be formatted as a JSON object, where keys are category names (strings) and values are lists of bulleted summary points (strings).")
    prompt_parts.append("Example JSON format: {\"Category One\": [\"Point 1.\", \"Point 2.\"], \"Category Two\": [\"Point A.\"]}")
    prompt_parts.append("Ensure the motivational quote is the very first thing in your response (without any prefix like 'Quote:'), followed by the separator '---SEPARATOR---', and then ONLY the JSON object for the news summary (without any leading/trailing text, explanations, or Markdown code block fences like ```json).") # <-- Emphasized "ONLY the JSON object"
    
    full_prompt = "\n".join(prompt_parts)

    if not Config.GEMINI_API_KEY or Config.GEMINI_API_KEY == 'YOUR_GEMINI_API_KEY_HERE':
        logger.error("Gemini API key not configured. Cannot generate summary and quote.")
        return "A new day, a fresh start!", {"Error": ["News summary not available due to API configuration issues."]}

    try:
        model = genai.GenerativeModel(GEMINI_MODEL)
        response = model.generate_content(full_prompt)
        
        full_output = response.text
        
        motivational_quote = default_quote
        categorized_news_summary = default_summary_dict

        if "---SEPARATOR---" in full_output:
            quote_part, summary_json_str = full_output.split("---SEPARATOR---", 1)
            motivational_quote = quote_part.strip()

            # --- NEW ROBUST PARSING LOGIC ---
            cleaned_json_str = summary_json_str.strip()
            
            # Check for and remove markdown code block fences
            if cleaned_json_str.startswith("```json"):
                cleaned_json_str = cleaned_json_str[len("```json"):].strip()
                if cleaned_json_str.endswith("```"):
                    cleaned_json_str = cleaned_json_str[:-len("```")].strip()
            elif cleaned_json_str.startswith("```"): # General markdown fence without language specifier
                cleaned_json_str = cleaned_json_str[len("```"):].strip()
                if cleaned_json_str.endswith("```"):
                    cleaned_json_str = cleaned_json_str[:-len("```")].strip()
            # --- END NEW ROBUST PARSING LOGIC ---

            # Log the cleaned string for debugging
            logger.info(f"Attempting to decode JSON: '{cleaned_json_str[:200]}...'")
            
            try:
                # Attempt to parse the cleaned summary part as JSON
                categorized_news_summary = json.loads(cleaned_json_str)
                
                # Basic validation that it's a dict and values are lists of strings
                if not isinstance(categorized_news_summary, dict):
                    logger.warning(f"Gemini summary is not a dictionary ({type(categorized_news_summary).__name__}). Falling back to default.")
                    categorized_news_summary = default_summary_dict
                else:
                    for key, val in categorized_news_summary.items():
                        if not isinstance(val, list):
                            logger.warning(f"Category '{key}' value is not a list. Converting to list of string.")
                            categorized_news_summary[key] = [str(val)] # Ensure it's a list of strings
                        else: # Ensure all items in the list are strings
                            categorized_news_summary[key] = [str(item).strip() for item in val if item is not None]
                            categorized_news_summary[key] = [item for item in categorized_news_summary[key] if item] # Remove empty strings

            except json.JSONDecodeError as json_err:
                logger.error(f"Failed to decode Gemini news summary as JSON: {json_err}. Cleaned output length: {len(cleaned_json_str)}, starts with: '{cleaned_json_str[:50]}...'", exc_info=True)
                categorized_news_summary = {"Parsing Error": ["Could not parse news summary due to format issues. Please try again later. (JSONDecodeError)"]}
            except Exception as parse_err:
                logger.error(f"Error validating parsed Gemini summary: {parse_err}", exc_info=True)
                categorized_news_summary = {"Parsing Error": ["An unexpected error occurred while processing news summary (Validation Error)."]}
        else:
            logger.warning("Gemini did not use the '---SEPARATOR---' as expected. Attempting to parse quote and summary heuristically.")
            # Fallback for unexpected format:
            # Assume the first line is the quote, rest is the raw summary
            lines = full_output.strip().split('\n', 1)
            if lines:
                motivational_quote = lines[0].strip()
                if len(lines) > 1:
                    raw_summary_text = lines[1].strip()
                    # Attempt to put the raw summary into a single general category
                    categorized_news_summary = {"General News": [raw_summary_text]}
                else:
                    categorized_news_summary = {"General News": ["No detailed summary available."]}
            else:
                motivational_quote = default_quote
                categorized_news_summary = default_summary_dict

        return motivational_quote, categorized_news_summary

    except Exception as e:
        logger.error(f"Error generating digest summary and quote with Gemini: {e}", exc_info=True)
        return "Embrace the day with an open mind and a curious heart!", {"API Error": ["Could not generate news summary at this time. Please check your API key or try again later."]}
