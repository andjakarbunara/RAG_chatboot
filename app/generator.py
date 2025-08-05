from transformers import pipeline

class AnswerGenerator:
    def __init__(self):
        self.generator = pipeline("text2text-generation", model="google/flan-t5-base")

    def generate(self, question, context):
        prompt = f"Answer the question based on the context:\nContext: {context}\nQuestion: {question}"
        result = self.generator(prompt, max_length=256, do_sample=True)
        return result[0]["generated_text"]
