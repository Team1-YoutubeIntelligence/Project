from Config import GROQ_API
from groq import Groq, GroqError

class GroqInterface:
    def __init__(self):
        self.api_key = GROQ_API
        self.max_completion_tokens = 10024
        if not self.api_key:
            raise ValueError("API Key missing. Set GROQ_API_KEY in your system variables.")
        try:
            #print (self.api_key)
            self.client = Groq(api_key=self.api_key)
            self.model = "openai/gpt-oss-20b"
        except Exception as e:
            print(f"Failed to initialize client {e}")
    
    def send_prompt(self, prompt: str, **kwargs) -> str:
        
        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[{"role": "user", "content": prompt}],
                max_tokens=self.max_completion_tokens,
                temperature=0.5
            )
            if not response.choices:
                print(f"ERROR, API returned no choices")
                return ""
            
            choice = response.choices[0]
            finish_reason = getattr(choice, 'finish_reason', None)
            if finish_reason == "length":
                print(f"Error, Warning: Response cut off due to max_tokens.")
            elif finish_reason and finish_reason not in ("stop", "stop_sequence"):
                print(f"Error, Unexpected finish_reason={finish_reason}")
            
            content = choice.message.content
            return content.strip() if content else ""
        
        except GroqError as e:
            error_type = type(e).__name__
            raise RuntimeError(f"Groq API {error_type}: {str(e)}")
        
        except Exception as e:
            raise RuntimeError(f"Unexpected Groq API error: {str(e)}")
