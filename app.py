import tika
from tika import parser
import re
import aiofiles
import os
from fastapi import FastAPI, UploadFile, File
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
import uvicorn

app = FastAPI()

# Mount a static directory to serve the HTML file
app.mount("/static", StaticFiles(directory="static"), name="static")

async def extract_text_from_file(file) -> str:
    """
    Extracts text from a file using Apache Tika and fixes broken email cases.
    """
    temp_file_path = None

    try:
        async with aiofiles.tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as temp_file:
            temp_file_path = temp_file.name
            content = await file.read()
            await temp_file.write(content)
            await file.seek(0)

        # Use Tika to extract text
        parsed = parser.from_file(temp_file_path)
        text = parsed.get("content", "")

        if not text:
            return ""
        else:
            # Email fix for split lines
            text = re.sub(
                r'([A-Za-z0-9._%+-]+)\s*\n\s*(@[A-Za-z0-9.-]+\.[A-Za-z]{2,})',
                r'\1\2',
                text
            )
            return text.strip()

    except Exception as e:
        print(f"Error extracting text: {e}")
        return ""

    finally:
        if temp_file_path and os.path.exists(temp_file_path):
            os.remove(temp_file_path)

@app.get("/", response_class=HTMLResponse)
async def get_upload_form():
    # Simple HTML form for file upload
    return """
    <!DOCTYPE html>
    <html>
    <head>
        <title>Upload Resume</title>
    </head>
    <body>
        <h1>Upload Resume to Test Email Extraction</h1>
        <form action="/upload" enctype="multipart/form-data" method="post">
            <input type="file" name="file" accept=".txt,.pdf">
            <input type="submit" value="Upload">
        </form>
    </body>
    </html>
    """

@app.post("/upload")
async def upload_file(file: UploadFile = File(...)):
    # Process the uploaded file and extract text
    extracted_text = await extract_text_from_file(file)
    return {
        "filename": file.filename,
        "extracted_text": extracted_text
    }

def create_test_resume():
    # Create a test resume file with a split email address
    resume_content = """John Doe
123 Main Street
Phone: (123) 456-7890
Email: user
name@gmail.com
Skills: Python, FastAPI, Data Analysis
"""
    with open("test_resume.txt", "w", encoding="utf-8") as f:
        f.write(resume_content)
    print("Test resume created at: test_resume.txt")

if __name__ == "__main__":
    # Create the test resume file
    create_test_resume()

    # Create a static directory for serving HTML (if it doesn't exist)
    if not os.path.exists("static"):
        os.makedirs("static")
    
    # Copy the HTML content to a file in the static directory (optional, for cleanliness)
    with open("static/index.html", "w") as f:
        f.write("""
        <!DOCTYPE html>
        <html>
        <head>
            <title>Upload Resume</title>
        </head>
        <body>
            <h1>Upload Resume to Test Email Extraction</h1>
            <form action="/upload" enctype="multipart/form-data" method="post">
                <input type="file" name="file" accept=".txt,.pdf">
                <input type="submit" value="Upload">
            </form>
        </body>
        </html>
        """)

    # Run the FastAPI server
    uvicorn.run(app, host="0.0.0.0", port=8000)