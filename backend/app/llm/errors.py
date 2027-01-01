class LLMError(Exception):

    MESSAGES = {
        "quota": "Model usage limit reached. Try again later.",
        "unavailable": "Model service is temporarily unavailable.",
        "timeout": "Model request timed out.",
        "invalid_response": "The model returned an invalid response.",
        "provider_error": "The model provider could not complete the request."
    }

    def __init__(self, code: str):
        self.code = code
        super().__init__(self.MESSAGES[code])