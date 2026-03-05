import os
import json
from google import genai
from backend.Config import GEMINI_API
from google.genai import errors, types


class GeminiInterface:
    def __init__(self, model_name: str = "gemini-3-flash-preview") -> None:
        self.api_key = os.getenv(GEMINI_API)
        if not self.api_key:
            raise ValueError("API Key missing. Set GEMINI_API_KEY in your system variables.")
        try:
            self.client = genai.Client(api_key=self.api_key)
            self.model_name = model_name
        except Exception as e:
            print(f"Failed to initialize client: {e}")

    def send_prompt(self, text: str, transcript: str = "", raw: bool = False, **kwargs) -> str:
        full_text : str = text
        if transcript:
            full_text = f"TRANSCRIPT:\n{transcript}\n\nINSTRUCTION:\n{text}"

        try:
            response = self.client.models.generate_content(
                model=self.model_name,
                contents=full_text,
                config=types.GenerateContentConfig(
                    max_output_tokens=kwargs.get("max_tokens", 2048),
                    temperature=kwargs.get("temperature", 0.5)
                )
            )
            if raw:
                return response
            return response.text

        except errors.ClientError as e:
            return f"API Error ({e.code}): {e.message}"
        except Exception as e:
            return f"Unexpected Error: {str(e)}"

    def json_wrapper(self, output: str) -> str:
        data = {"gemini_response": output}
        return json.dumps(data, indent=4)


if __name__ == "__main__":
    gem = GeminiInterface()
    default_transcript = (
        "0:00 I don't buy Mario Tennis games with a "
        "0:01 story mode. Okay, that's like buying "
        "0:03 Zelda for its fishing mini game."
    )
    user_prompt = input("Input your prompt to extract from transcript:\n")
    raw_input_val = input("Would you like the raw data? (Y/N) \n").upper().strip()
    raw_data = (raw_input_val == 'Y')

    result = gem.send_prompt(user_prompt, transcript=default_transcript, raw=raw_data)
    if raw_data:
        print("-- Raw Data --")
        print(f"Type: {type(result)}")
        if hasattr(result, "metadata"):
            print(f"Tokens: {result.usage_metadata.total_token_count}")
        print(result)
    else:
        formatted_output = gem.json_wrapper(result)
        print("\n--JSON--")
        print(formatted_output)
