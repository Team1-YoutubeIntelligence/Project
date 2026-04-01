from Config import GROQ_API
from groq import Groq

class GroqInterface:
    def __init__(self):
        self.api_key = GROQ_API
        #print (self.api_key)
        self.client = Groq(api_key=self.api_key)
        self.model = "llama-3.3-70b-versatile"
        self.max_completion_tokens = 8192
        if not self.api_key:
            raise ValueError("API Key missing. Set GROQ_API_KEY in your system variables.")
    
    def send_prompt(self, prompt: str) -> str:
        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[{"role": "user", "content": prompt}],
                max_tokens=self.max_completion_tokens,
                temperature=0.5
            )
            return response.choices[0].message.content
        except Exception as e:
            raise RuntimeError(f"Groq API error: {str(e)}")
