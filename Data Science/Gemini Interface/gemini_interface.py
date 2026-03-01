import os
import json
from google import genai
from google.genai import errors, types

class GeminiInterface:
    def __init__(self, model_name: str = "gemini-3-flash-preview"):
        self.api_key = os.getenv("GEMINI_API_KEY")
        if not self.api_key:
            raise ValueError("API Key missing, Set GEMINI_API_KEY in your system variables.")
        try:
            self.client = genai.Client(api_key = self.api_key)
            self.model_name = model_name
        except Exception as e:
            print(f"Failed to initialize client {e}")

    def send_prompt(self, text: str, transcript: str = "", raw: bool = False, **kwargs) -> str:

        FullText = text
        if transcript:
            FullText = f"TRANSCRIPT:\n{transcript}\n\nINSTRUCTION:\n{text}"
        try:
            response = self.client.models.generate_content(
                model= self.model_name,
                contents= FullText,
                config=types.GenerateContentConfig(max_output_tokens=kwargs.get("max_tokens", 2048),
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

    def JSONWrapper(self, output: str):
    
        data = {"gemini_response": output}
        return json.dumps(data, indent=4)
    
if __name__ == "__main__":
    gem = GeminiInterface()
    DefaultTranscript = "0:00 I don't buy Mario Tennis games with a 0:01story mode. Okay, that's like buying0:03Zelda for its fishing mini game. Nick,0:05there s one thing that people are0:06missing with Mario Tennis Fever, and0:08that it s actually kind of awesome. I0:10have no idea if you agree with me on0:11 this, by the way, or not. But even0:12 though I have my misgivings with it, I 0:14think the story mode is freaking stupid.0:16Um, this is the first Mario Tennis game0:18I've actually wanted to play in like 200:20years. And that's why I'm kind of0:21surprised seeing a lot of reactions to0:23it, like writing it off for having only0:24 a 4 hours story mode. If I had to play"
    user_prompt = input("Input your prompt to extract from transcript:\n")
    raw_input = input("Would you like the raw data? (Y/N) \n").upper().strip()
    raw_data = (raw_input == 'Y')
    
    result = gem.send_prompt(user_prompt, transcript=DefaultTranscript, raw=raw_data)
    if raw_data:
        print("-- Raw Data --")
        print(f"Type: {type(result)}")
        if hasattr(result, "metadata"):
            print(f"Tokens: {result.usage_metadata.total_token_count}")
        print(result)
    else:
        FormattedOutput = gem.JSONWrapper(result)
        print("\n--JSON--")

        print(FormattedOutput)
