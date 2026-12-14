import os
import fitz  # PyMuPDF
from dotenv import load_dotenv
from groq import Groq

load_dotenv()  # Load environment variables from .env file

client = Groq(api_key=os.getenv("GROQ_API_KEY"))


def extract_text_from_pdf(uploaded_file):
    """
    Extracts text from a PDF file using PyMuPDF.

    Args:
        uploaded_file: The uploaded PDF file.

    Returns:
        str: The extracted text from the PDF file.
    """
    doc = fitz.open(stream=uploaded_file.read(), filetype="pdf")
    text = ""
    for page in doc:
        text += page.get_text()
    doc.close()
    return text


def ask_Groq(prompt, max_tokens=500, model="openai/gpt-oss-20b", temperature=0.7):
    """
    Send a prompt to Groq and get a response.

    Args:
        prompt (str): The prompt to send to Groq.
        max_tokens (int): Maximum tokens to generate.
        model (str): The Groq model ID to use for generating the response.
        temperature (float): The sampling temperature for the response.

    Returns:
        str: The response from Groq.
    """
    response = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "user", "content": prompt}
        ],
        temperature=temperature,
        max_tokens=max_tokens,
    )
    return response.choices[0].message.content